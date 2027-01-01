# SPDX-License-Identifier: MIT

import asyncio
import logging
from contextlib import suppress
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import aiohttp
import discord
from discord.ext import tasks
from redbot.core import Config, commands

from .catalog import Catalog, CatalogError, Keys
from .display import NO_PINGS, AttachmentRequired, credits, film_list

BERLIN = ZoneInfo("Europe/Berlin")
CHECK_TIME = time(15, tzinfo=BERLIN)
WEEK = timedelta(days=6)  # Including today.
log = logging.getLogger("red.movies")


def today() -> date:
    return datetime.now(BERLIN).date()


def can_post(channel, member):
    perms = channel.permissions_for(member)
    return perms.view_channel and perms.send_messages and perms.embed_links


def release_window(settings, day):
    """Include late listings but skip every film already announced, even earlier today."""
    first = max(day - WEEK, date.fromisoformat(settings["started"]))
    history = {
        stamp: ids
        for stamp, ids in settings["history"].items()
        if first.isoformat() <= stamp <= day.isoformat()
    }
    return first, history


async def new_releases(catalog, first, day, history):
    previous = frozenset(mid for ids in history.values() for mid in ids)
    return await catalog.releases(first, day, force=True, exclude=previous)


def notice(catalog, *, search=False):
    warning = catalog.availability.warning if search else catalog.warning
    return f"\n⚠️ {warning}" if warning else ""


class Movies(commands.Cog):
    """Digitalstarts in Deutschland und Auslandsangebote mit deutscher Tonspur.

    Quellen und Datenschutz unter [p]movies credits und
    <https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot/blob/main/docs/MOVIES.md>
    """

    def __init__(self, bot):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=816629615673486, force_registration=True)
        self.config.register_guild(channel_id=None, started=None, history={}, message_id=None)
        self.config.register_global(audio_misses={})
        self._catalog = None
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
            self._catalog = Catalog(self.session, keys, audio_misses=self.config.audio_misses)
        return self._catalog

    async def _daily(self, guild):
        config = self.config.guild(guild)
        day = today()
        key = day.isoformat()
        async with self._publish:
            settings = await config.all()
            channel = guild.get_channel(settings["channel_id"])
            if not isinstance(channel, discord.TextChannel):
                return "Bitte zuerst mit `movies setchannel #bot` einen Textkanal auswählen."
            if not can_post(channel, guild.me):
                return "Im Zielkanal fehlen Leserechte, Schreibrechte oder „Links einbetten“."
            if key in settings["history"]:
                return "Die heutige Prüfung wurde bereits gestartet."

            first, history = release_window(settings, day)
            # Claim the day before any network call, even if it fails or finds no films.
            history[key] = []
            await config.history.set(history)

        catalog = await self._api()
        edition = await new_releases(catalog, first, day, history)
        if not edition:
            if catalog.warning:
                return "Bisher keine neuen Digitalstarts bestätigt." + notice(catalog)
            return "Keine neuen Digitalstarts mit Anbietern gefunden."

        async with self._publish:
            # Settings, day and permissions can change while TMDB is responding.
            state = await config.all()
            if (
                state["channel_id"] != channel.id
                or state["started"] != settings["started"]
                or state["history"].get(key) != []
                or day != today()
                or not can_post(channel, guild.me)
                or await self.bot.cog_disabled_in_guild(self, guild)
            ):
                return "Tagespost wegen geänderter Einstellungen oder Tageswechsel übersprungen."
            payload = film_list(
                f"Neu digital · {day:%d.%m.%Y}",
                edition,
                attach_files=channel.permissions_for(guild.me).attach_files,
            )
            message = await channel.send(**payload)
            history[key] = sorted({m.id for m in edition})
            await config.set(dict(state, history=history, message_id=message.id))
            return "Tagespost gesendet." + notice(catalog)

    async def _check(self, guild):
        try:
            async with asyncio.timeout(180):
                result = await self._daily(guild)
        except (CatalogError, AttachmentRequired) as exc:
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
        log.info("Tägliche Filmprüfung · %s", result)
        return result

    @tasks.loop(time=CHECK_TIME)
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

    async def _show(self, ctx, *, days=1, query=None, preview=False, daily=False):
        permissions = ctx.channel.permissions_for(ctx.me)
        if not permissions.embed_links:
            await ctx.send("Für die Filmliste brauche ich „Links einbetten“.")
            return
        try:
            async with ctx.typing(), asyncio.timeout(180):
                catalog = await self._api()
                day = today()
                if query:
                    films = await catalog.search(query)
                    title = "Filmsuche"
                elif daily:
                    settings = await self.config.guild(ctx.guild).all()
                    if not settings["channel_id"] or not settings["started"]:
                        await ctx.send(
                            "Kein Tagespost eingerichtet. Nutze `movies test` für die Wochenliste."
                        )
                        return
                    first, history = release_window(settings, day)
                    films = await new_releases(catalog, first, day, history)
                    title = f"Vorschau · 15:00 Uhr · {day:%d.%m.%Y}"
                else:
                    first = day - timedelta(days=days - 1)
                    films = await catalog.releases(first, day)
                    title = f"Neu digital · {day:%d.%m.%Y}"
                    if days > 1:
                        title = f"Digitalstarts · {first:%d.%m.} – {day:%d.%m.%Y}"
                    if preview:
                        title = "Vorschau · letzte Digitalstarts"
        except CatalogError as exc:
            await ctx.send(str(exc))
            return
        except (TimeoutError, KeyError, TypeError, ValueError, AttributeError):
            await ctx.send(
                "Die Filmdaten sind momentan unvollständig. Bitte später erneut versuchen."
            )
            return
        warning = notice(catalog, search=bool(query))
        if daily:
            log.info("Manuelle Filmvorschau · %d Treffer%s", len(films), warning)
        if not films:
            reason = "Keine Digitalstarts mit Anbietern in diesem Zeitraum."
            if query:
                reason = "Kein Film gefunden."
            elif warning:
                reason = "Bisher keine neuen Digitalstarts bestätigt."
            elif daily:
                reason = "Aktuell keine neuen Digitalstarts für den Tagespost."
            await ctx.send(reason + warning)
            return
        try:
            payload = film_list(title, films, attach_files=permissions.attach_files)
        except AttachmentRequired as exc:
            await ctx.send(str(exc))
            return
        payload["content"] += warning
        await ctx.send(**payload)

    @commands.group(invoke_without_command=True)
    @commands.guild_only()
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def movies(self, ctx):
        """Zeigt heutige Digitalstarts in Deutschland und im Ausland mit deutschem Ton."""
        await self._show(ctx)

    @movies.command(name="week")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def movies_week(self, ctx):
        """Zeigt die Digitalstarts der letzten sieben Tage einschließlich heute."""
        await self._show(ctx, days=7)

    @movies.command(name="test")
    @commands.cooldown(1, 15, commands.BucketType.user)
    async def movies_test(self, ctx):
        """Zeigt die vollständige Wochenliste als Vorschau ohne Tagespost."""
        await self._show(ctx, days=7, preview=True)

    @movies.command(name="preview")
    @commands.has_permissions(manage_guild=True)
    @commands.cooldown(1, 60, commands.BucketType.guild)
    @commands.max_concurrency(1, per=commands.BucketType.guild)
    async def movies_preview(self, ctx):
        """Prüft wie um 15 Uhr im aktuellen Kanal. Ändert den Tagespost und Verlauf nicht."""
        await self._show(ctx, daily=True)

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

    async def _send_status(self, ctx):
        keys = await Keys.read(self.bot)
        channel = ctx.guild.get_channel(await self.config.guild(ctx.guild).channel_id())
        target = (
            f"{channel.mention} · täglich um {CHECK_TIME:%H:%M} Uhr Berliner Zeit"
            if channel and channel.permissions_for(ctx.author).view_channel
            else "aus oder nicht sichtbar"
        )
        tmdb = "eingerichtet" if keys.token or keys.api_key else "fehlt"
        omdb = "eingerichtet" if keys.omdb else "fehlt (optional)"
        audio = "eingerichtet" if keys.movieofthenight or keys.rapidapi else "aus · nur Deutschland"
        if self._catalog and self._catalog.keys == keys:
            if self._catalog.omdb_failed:
                omdb = "Abruf fehlgeschlagen. Zugang oder Kontingent prüfen."
            audio = self._catalog.availability.status
        status = self._status.get(
            ctx.guild.id, "Seit dem Laden noch kein automatischer 15-Uhr-Lauf."
        )
        await ctx.send(
            f"**Tagespost** · {target}\n**TMDB** · {tmdb}  |  **OMDb** · {omdb}\n"
            f"**Movie of the Night** · {audio}\n{status}",
            allowed_mentions=NO_PINGS,
        )

    @movies.command(name="status")
    async def movies_status(self, ctx):
        """Zeigt den Zeitplan, die letzte Prüfung und die eingerichteten Dienste."""
        await self._send_status(ctx)

    @movies.command(name="check")
    @commands.has_permissions(manage_guild=True)
    async def movies_check(self, ctx):
        """Zeigt den Status der täglichen Prüfung, ohne einen neuen Abruf zu starten."""
        await self._send_status(ctx)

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
            f"Ich prüfe täglich um {CHECK_TIME:%H:%M} Uhr Berliner Zeit und poste "
            f"bei neuen Filmen eine Liste in {channel.mention}.",
            allowed_mentions=NO_PINGS,
        )
