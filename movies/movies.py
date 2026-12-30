# SPDX-License-Identifier: MIT

import asyncio
import logging
from contextlib import suppress
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import aiohttp
import discord
from discord.ext import tasks
from redbot.core import Config, commands

from .catalog import Catalog, CatalogError, Keys
from .display import NO_PINGS, FilmList, credits

BERLIN = ZoneInfo("Europe/Berlin")
WEEK = timedelta(days=6)  # Including today.
log = logging.getLogger("red.movies")


def today() -> date:
    return datetime.now(BERLIN).date()


def can_post(channel, member):
    perms = channel.permissions_for(member)
    return perms.view_channel and perms.send_messages and perms.embed_links


class Movies(commands.Cog):
    """Digitalstarts und Plattformen in Deutschland. Tagesposts sind anfangs aus.

    Quellen und Datenschutz unter [p]movies credits und
    <https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot/blob/main/docs/MOVIES.md>
    """

    def __init__(self, bot):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=816629615673486, force_registration=True)
        self.config.register_guild(channel_id=None, started=None, history={}, message_id=None)
        self._catalog = None
        self._active = {}
        self._status = {}
        self._publish = asyncio.Lock()

    async def cog_load(self):
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))
        self.poll.start()

    async def cog_unload(self):
        task = self.poll.get_task()
        self.poll.cancel()
        if task:
            with suppress(asyncio.CancelledError):
                await task
        for view in self._active.values():
            view.stop()
        await self.session.close()

    async def red_get_data_for_user(self, *, user_id: int):
        return {}

    async def red_delete_data_for_user(self, **kwargs):
        """No user-specific data. Red manages shared API keys."""

    async def _api(self):
        keys = await Keys.read(self.bot)
        if not (keys.token or keys.api_key):
            raise CatalogError(
                "TMDB fehlt. Der Bot-Owner kann den Zugang per DM mit `set api tmdb` einrichten."
            )
        if self._catalog is None or self._catalog.keys != keys:
            self._catalog = Catalog(self.session, keys)
        return self._catalog

    async def _daily(self, guild, *, force=False):
        config = self.config.guild(guild)
        settings = await config.all()
        channel = guild.get_channel(settings["channel_id"])
        if not isinstance(channel, discord.TextChannel):
            return "Bitte zuerst mit `movies setchannel #bot` einen Textkanal auswählen."
        if not can_post(channel, guild.me):
            return "Im Zielkanal fehlen Leserechte, Schreibrechte oder „Links einbetten“."

        day = today()
        key = day.isoformat()
        first = max(day - WEEK, date.fromisoformat(settings["started"]))
        catalog = await self._api()
        previous = frozenset(
            mid
            for stamp, ids in settings["history"].items()
            if first.isoformat() <= stamp < key
            for mid in ids
        )
        edition = await catalog.releases(first, day, force=force, exclude=previous)

        async with self._publish:
            # Settings, day and permissions can change while TMDB is responding.
            state = await config.all()
            if (
                state["channel_id"] != channel.id
                or state["started"] != settings["started"]
                or day != today()
                or not can_post(channel, guild.me)
                or await self.bot.cog_disabled_in_guild(self, guild)
            ):
                return "Tagespost wegen geänderter Einstellungen oder Tageswechsel übersprungen."
            history = {
                stamp: ids
                for stamp, ids in state["history"].items()
                if first.isoformat() <= stamp <= key
            }
            if not edition:
                if history != state["history"]:
                    await config.history.set(history)
                if key not in history:
                    self._active.pop(guild.id, None)
                return "Keine neuen Digitalstarts mit Anbietern gefunden."

            message_id = state["message_id"] if key in history else None
            active = self._active.get(guild.id)
            if message_id and active and active.movies == edition and not active.is_finished():
                return "Die heutige Liste ist aktuell."
            view = FilmList(f"Neu digital · {day:%d.%m.%Y}", edition, daily=True)
            if message_id:
                try:
                    view.message = await channel.get_partial_message(message_id).edit(
                        **view.payload()
                    )
                except discord.NotFound:
                    return (
                        "Der heutige Post wurde entfernt. Der nächste Tagespost ist morgen möglich."
                    )
            else:
                view.message = await channel.send(**view.payload())

            # Only replace controls on this message. Yesterday's buttons expire on their own.
            if active and message_id:
                active.stop()
            self._active[guild.id] = view
            history[key] = sorted(set(history.get(key, [])) | {m.id for m in edition})
            await config.set(dict(state, history=history, message_id=view.message.id))
            return "Tagespost aktualisiert." if message_id else "Tagespost gesendet."

    async def _check(self, guild, *, force=False):
        try:
            async with asyncio.timeout(180):
                result = await self._daily(guild, force=force)
        except CatalogError as exc:
            result = str(exc)
        except discord.HTTPException:
            result = "Discord konnte den Tagespost nicht speichern. Bitte die Kanalrechte prüfen."
        except TimeoutError:
            result = "Zeitüberschreitung beim Abruf. Die nächste Prüfung folgt automatisch."
        except (KeyError, ValueError, TypeError, AttributeError, OSError, RuntimeError) as exc:
            # Keep the scheduler alive for other servers. Never log raw API responses or URLs.
            log.warning("Filmprüfung fehlgeschlagen (%s).", type(exc).__name__)
            result = "Filmprüfung fehlgeschlagen. Bitte später erneut versuchen."
        self._status[guild.id] = f"{datetime.now(BERLIN):%d.%m. %H:%M} Uhr · {result}"
        return result

    @tasks.loop(hours=1)
    async def poll(self):
        for guild_id, settings in (await self.config.all_guilds()).items():
            guild = self.bot.get_guild(guild_id)
            if (
                guild
                and settings["channel_id"]
                and not await self.bot.cog_disabled_in_guild(self, guild)
            ):
                await self._check(guild)

    @poll.before_loop
    async def _ready(self):
        await self.bot.wait_until_red_ready()

    async def _show(self, ctx, *, days=1, query=None, preview=False):
        if not ctx.channel.permissions_for(ctx.me).embed_links:
            await ctx.send("Für die Filmliste brauche ich „Links einbetten“.")
            return
        try:
            async with ctx.typing(), asyncio.timeout(180):
                catalog = await self._api()
                day = today()
                if query:
                    films = await catalog.search(query)
                    title = "Filmsuche"
                else:
                    first = day - timedelta(days=days - 1)
                    films = await catalog.releases(first, day)
                    title = f"Neu digital · {day:%d.%m.%Y}"
                    if days > 1:
                        title = f"Digitalstarts · {first:%d.%m.} – {day:%d.%m.%Y}"
                    if preview:
                        title = "Vorschau · letzte Digitalstarts"
                        films = films[:3]
        except CatalogError as exc:
            await ctx.send(str(exc))
            return
        except (TimeoutError, KeyError, TypeError, ValueError, AttributeError):
            await ctx.send(
                "Die Filmdaten sind momentan unvollständig. Bitte später erneut versuchen."
            )
            return
        if not films:
            await ctx.send(
                "Kein Film gefunden."
                if query
                else "Keine Digitalstarts mit Anbietern in diesem Zeitraum."
            )
            return
        view = FilmList(title, films)
        view.message = await ctx.send(**view.payload())

    @commands.group(invoke_without_command=True)
    @commands.guild_only()
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def movies(self, ctx):
        """Zeigt heutige Digitalstarts in Deutschland mit allen gemeldeten Plattformen."""
        await self._show(ctx)

    @movies.command(name="week")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def movies_week(self, ctx):
        """Zeigt die Digitalstarts der letzten sieben Tage einschließlich heute."""
        await self._show(ctx, days=7)

    @movies.command(name="test")
    @commands.cooldown(1, 15, commands.BucketType.user)
    async def movies_test(self, ctx):
        """Zeigt bis zu drei echte Wochenstarts als Vorschau ohne Tagespost."""
        await self._show(ctx, days=7, preview=True)

    @movies.command(name="search")
    @commands.cooldown(1, 10, commands.BucketType.user)
    @commands.max_concurrency(1, per=commands.BucketType.guild)
    async def movies_search(self, ctx, *, title: str):
        """Sucht bis zu fünf Filme samt Anbietern. Der Suchtext geht an TMDB."""
        if not 1 <= len(title.strip()) <= 150:
            await ctx.send("Gib einen Filmtitel mit 1 bis 150 Zeichen ein.")
            return
        await self._show(ctx, query=title.strip())

    @movies.command(name="credits")
    async def movies_credits(self, ctx):
        """Zeigt die Quellen und Lizenzhinweise für Movies."""
        await ctx.send(embed=credits(), allowed_mentions=NO_PINGS)

    @movies.command(name="status")
    async def movies_status(self, ctx):
        """Zeigt den Zielkanal, die letzte Prüfung und die eingerichteten Dienste."""
        keys = await Keys.read(self.bot)
        channel = ctx.guild.get_channel(await self.config.guild(ctx.guild).channel_id())
        target = (
            channel.mention
            if channel and channel.permissions_for(ctx.author).view_channel
            else "aus oder nicht sichtbar"
        )
        tmdb = "eingerichtet" if keys.token or keys.api_key else "fehlt"
        omdb = "eingerichtet" if keys.omdb else "fehlt (optional)"
        if self._catalog and self._catalog.keys == keys and self._catalog.omdb_failed:
            omdb = "Abruf fehlgeschlagen. Zugang oder Kontingent prüfen."
        status = self._status.get(ctx.guild.id, "Seit dem Laden noch keine Prüfung.")
        await ctx.send(
            f"**Tagespost** · {target}\n**TMDB** · {tmdb}  |  **OMDb** · {omdb}\n{status}",
            allowed_mentions=NO_PINGS,
        )

    @movies.command(name="check")
    @commands.has_permissions(manage_guild=True)
    @commands.cooldown(1, 60, commands.BucketType.guild)
    async def movies_check(self, ctx):
        """Prüft jetzt und aktualisiert den Post im eingestellten Kanal."""
        async with ctx.typing():
            result = await self._check(ctx.guild, force=True)
        await ctx.send(result)

    @movies.command(name="setchannel")
    @commands.has_permissions(manage_guild=True)
    async def movies_setchannel(self, ctx, channel: Literal["off"] | discord.TextChannel):
        """Aktiviert den Tagespost in #kanal oder schaltet ihn mit off ab."""
        config = self.config.guild(ctx.guild)
        if channel != "off":
            if channel.guild != ctx.guild or not channel.permissions_for(ctx.author).view_channel:
                await ctx.send("Wähle einen für dich sichtbaren Textkanal dieses Servers.")
                return
            if not can_post(channel, ctx.me):
                await ctx.send("Ich muss dort lesen, schreiben und Links einbetten können.")
                return
            try:
                await self._api()
            except CatalogError as exc:
                await ctx.send(str(exc))
                return
        async with self._publish:
            if channel == "off" or await config.channel_id() != channel.id:
                if active := self._active.pop(ctx.guild.id, None):
                    active.stop()
                    if len(active.pages) > 1:
                        await active.on_timeout()
                self._status.pop(ctx.guild.id, None)
                if channel == "off":
                    await config.clear()
                else:
                    await config.set(
                        {
                            "channel_id": channel.id,
                            "started": today().isoformat(),
                            "history": {},
                            "message_id": None,
                        }
                    )
        if channel == "off":
            await ctx.send("Die automatischen Filmnachrichten sind ausgeschaltet.")
            return
        await ctx.send(
            f"Stündliche Prüfung aktiv. Pro Tag erscheint höchstens eine Filmliste in {channel.mention}.",
            allowed_mentions=NO_PINGS,
        )
        async with ctx.typing():
            result = await self._check(ctx.guild)
        await ctx.send(result)
