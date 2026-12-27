# SPDX-License-Identifier: MIT

import asyncio
import logging
import random
import re
from configparser import Error as ConfigError
from contextlib import suppress
from datetime import datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

import asyncpraw
import discord
from asyncpraw.exceptions import AsyncPRAWException
from asyncprawcore.exceptions import AsyncPrawcoreException
from discord.ext import tasks
from redbot.core import Config, commands

from .reddit_api import REDDIT, ApiSetup, user_agent

log = logging.getLogger("red.memes")
BERLIN = ZoneInfo("Europe/Berlin")
REDDIT_ERRORS = (AsyncPRAWException, AsyncPrawcoreException, TimeoutError)
POST_PATTERN = re.compile(
    r"Meme · Reddit · `u/[A-Za-z0-9_-]+` · <https://www\.reddit\.com/comments/[a-z0-9]+/>"
)


async def _pick_post(reddit: asyncpraw.Reddit, name: str) -> str | None:
    subreddit = await reddit.subreddit(name, fetch=True)
    if getattr(subreddit, "over18", True) or getattr(subreddit, "subreddit_type", None) != "public":
        return None

    candidates = []
    async for post in subreddit.hot(limit=50):
        if (
            getattr(post, "over_18", True)
            or getattr(post, "spoiler", False)
            or getattr(post, "removed_by_category", None)
            or getattr(post, "stickied", False)
            or getattr(post, "post_hint", None) not in {"image", "hosted:video", "rich:video"}
        ):
            continue
        author = getattr(post.author, "name", None)
        if author:
            link = f"Meme · Reddit · `u/{author}` · <https://www.reddit.com/comments/{post.id}/>"
            if POST_PATTERN.fullmatch(link):
                candidates.append(link)
    return random.choice(candidates) if candidates else None


async def _send_post(channel, link: str) -> None:
    # A title-free permalink keeps the original context and avoids rehosting media.
    await channel.send(
        link,
        suppress_embeds=True,
        allowed_mentions=discord.AllowedMentions.none(),
        delete_after=86400,
    )


class Memes(commands.Cog):
    """Verlinkt öffentliche Meme-Beiträge. Tagesposts sind standardmäßig aus.

    Datenschutz: <https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot/blob/main/docs/MEMES.md>
    """

    def __init__(self, bot):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=816629615673485, force_registration=True)
        self.config.register_guild(channel_id=None)
        self.reddit = None
        self._reddit_status = "Zugang fehlt."
        self._updates = asyncio.Lock()
        self._requests = set()
        self._closed = False

    async def cog_load(self):
        self._closed = False
        await self._configure_reddit(await self.bot.get_shared_api_tokens(REDDIT.name))

    async def cog_unload(self):
        self._closed = True
        async with self._updates:
            await self._replace_reddit(None)

    @commands.Cog.listener()
    async def on_red_api_tokens_update(self, service_name, api_tokens):
        if service_name == REDDIT.name:
            await self._configure_reddit(api_tokens)

    async def _configure_reddit(self, tokens):
        async with self._updates:
            if self._closed:
                return
            client = None
            try:
                source, values = await REDDIT.resolve(tokens)
                missing = [key for key in REDDIT.fields if not values.get(key)]
                if not source:
                    self._reddit_status = "Zugang fehlt."
                elif missing:
                    fields = ", ".join(f"`{key}`" for key in missing)
                    self._reddit_status = f"{source} unvollständig. Bitte ergänze {fields}."
                else:
                    # Red's built-in set api form splits tokens on spaces. Accept u/name there.
                    if match := re.fullmatch(r"/?u/([A-Za-z0-9_-]{1,20})", values["user_agent"]):
                        values["user_agent"] = user_agent(match[1])
                    client = asyncpraw.Reddit(**values)
                    self._reddit_status = f"Zugang aus {source} geladen."
            except (*REDDIT_ERRORS, ConfigError, OSError, ValueError, RuntimeError) as exc:
                self._reddit_status = "Zugang konnte nicht geladen werden."
                log.warning("Reddit-Einrichtung fehlgeschlagen (%s).", type(exc).__name__)
            await self._replace_reddit(client)

    async def _replace_reddit(self, client):
        previous, self.reddit = self.reddit, client
        if client is None:
            task = self.daily_post.get_task()
            if task is not None and not task.done():
                self.daily_post.cancel()
                with suppress(asyncio.CancelledError):
                    await task
        elif not self.daily_post.is_running():
            self.daily_post.start()

        if previous is not None:
            # Only wait for the requests that were using the previous session.
            if self._requests:
                await asyncio.wait(self._requests)
            await previous.close()

    async def _fetch(self, subreddit: str) -> str | None:
        client = self.reddit
        if client is None:
            return None
        request = asyncio.create_task(_pick_post(client, subreddit))
        self._requests.add(request)
        request.add_done_callback(self._requests.discard)
        async with asyncio.timeout(30):
            link = await request
        return link if self.reddit is client else None

    async def red_get_data_for_user(self, *, user_id: int):
        return {}

    async def red_delete_data_for_user(self, **kwargs):
        """Only server configuration is stored by this cog. Red manages shared API keys."""

    @commands.command()
    @commands.is_owner()
    async def memeapi(self, ctx):
        """Zeigt den Reddit-Status und öffnet die API-Einrichtung für den Bot-Owner."""
        await ctx.send(
            f"**Reddit** · {self._reddit_status}\n"
            "Red speichert Zugänge botweit. Gib die Daten nur im Formular ein.\n"
            f"Gespeicherte Dienste anzeigen mit `{ctx.clean_prefix}set api list`.",
            view=ApiSetup(ctx.clean_prefix),
            delete_after=180,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @commands.command()
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def memechannel(self, ctx, channel: Literal["off"] | discord.TextChannel):
        """Tagespost aus r/memes um 21 Uhr aktivieren (#kanal) oder abschalten (off)."""
        config = self.config.guild(ctx.guild)
        if channel == "off":
            await config.clear()
            await ctx.send("Tägliche Meme-Links sind ausgeschaltet.")
            return
        if self.reddit is None:
            await ctx.send(f"Der Bot-Owner kann Reddit mit `{ctx.clean_prefix}memeapi` einrichten.")
            return
        if channel.guild != ctx.guild or not channel.permissions_for(ctx.author).view_channel:
            await ctx.send("Wähle einen für dich sichtbaren Textkanal dieses Servers.")
            return
        permissions = channel.permissions_for(ctx.me)
        if not permissions.view_channel or not permissions.send_messages:
            await ctx.send("Ich muss den Zielkanal sehen und dort schreiben können.")
            return
        await config.channel_id.set(channel.id)
        await ctx.send(f"Täglicher Meme-Link um 21 Uhr Berliner Zeit in {channel.mention}.")

    @tasks.loop(time=time(21, tzinfo=BERLIN))
    async def daily_post(self):
        for guild_id, settings in (await self.config.all_guilds()).items():
            guild = self.bot.get_guild(guild_id)
            if not guild or await self.bot.cog_disabled_in_guild(self, guild):
                continue
            channel = guild.get_channel(settings["channel_id"])
            if not isinstance(channel, discord.TextChannel):
                continue
            try:
                link = await self._fetch("memes")
                if link and await self.config.guild(guild).channel_id() == channel.id:
                    await _send_post(channel, link)
            except (*REDDIT_ERRORS, discord.HTTPException) as exc:
                log.warning("Tagespost fehlgeschlagen (%s).", type(exc).__name__)

    @daily_post.before_loop
    async def _wait_until_ready(self):
        await self.bot.wait_until_red_ready()

    @commands.command()
    @commands.guild_only()
    @commands.cooldown(1, 5, commands.BucketType.user)
    @commands.max_concurrency(1, per=commands.BucketType.guild)
    async def post(self, ctx, subreddit: str):
        """Verlinkt einen zufälligen Beitrag, z. B. aus memes.

        Der angegebene Subreddit-Name geht an Reddit. Datenschutz siehe `help Memes`.
        """
        if not re.fullmatch(r"[A-Za-z0-9_]{2,21}", subreddit):
            await ctx.send("Gib nur den Subreddit-Namen ein, zum Beispiel `memes`.")
            return
        if self.reddit is None:
            await ctx.send(f"Der Bot-Owner kann Reddit mit `{ctx.clean_prefix}memeapi` einrichten.")
            return
        try:
            link = await self._fetch(subreddit)
        except REDDIT_ERRORS as exc:
            log.warning("Reddit-Abfrage fehlgeschlagen (%s).", type(exc).__name__)
            await ctx.send("Subreddit nicht erreichbar. Prüfe den Namen oder versuche es später.")
            return
        if not link:
            await ctx.send("Keine passenden öffentlichen Beiträge gefunden.")
            return
        await _send_post(ctx.channel, link)

    @commands.command()
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(read_message_history=True)
    async def memedelete(self, ctx):
        """Entfernt heutige Meme-Links dieses Bots im aktuellen Kanal (Berliner Zeit)."""
        today = datetime.now(BERLIN).replace(hour=0, minute=0, second=0, microsecond=0)
        count = 0
        try:
            async for message in ctx.channel.history(after=today, limit=None):
                if message.author.id != ctx.me.id or not POST_PATTERN.fullmatch(message.content):
                    continue
                try:
                    await message.delete()
                except discord.NotFound:
                    continue
                count += 1
        except discord.HTTPException:
            await ctx.send(f"{count} Meme-Links gelöscht. Discord hat den Vorgang unterbrochen.")
            return
        await ctx.send(f"Heute entfernte Meme-Links: {count}.")
