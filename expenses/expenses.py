# SPDX-License-Identifier: MIT
import asyncio
from collections import OrderedDict
from contextlib import suppress
from datetime import datetime
from io import BytesIO

import discord
from redbot.core import Config, commands

from .charts import describe, pages, render
from .data import BERLIN, Entry, Period, clean_label, key, parse_line, parse_period, summarize

LIFETIME = 30 * 60
CACHED_PAGES = 6
NO_PINGS = discord.AllowedMentions.none()


async def collect(channel, period: Period, member_id: int | None):
    entries = []
    async for msg in channel.history(
        limit=None, after=period.after, before=period.before, oldest_first=False
    ):
        if (
            msg.author.bot
            or msg.webhook_id
            or (member_id is not None and msg.author.id != member_id)
            or "€" not in msg.content
        ):
            continue
        for line in msg.content.splitlines():
            if parsed := parse_line(line):
                cents, title = parsed
                entries.append(
                    Entry(
                        msg.author.id,
                        msg.author.display_name,
                        msg.created_at.astimezone(BERLIN).date(),
                        title,
                        cents,
                    )
                )
    return entries


def _render_page(report, mode, page):
    return render(report, mode, page).getvalue(), describe(report, mode, page)


class ReportView(discord.ui.View):
    """Update a single, temporary channel message. Never redirect a report."""

    def __init__(self, report, channel_id):
        # A normal View timeout restarts on every interaction. Expire once after sending.
        super().__init__(timeout=None)
        self.report = report
        self.channel_id = channel_id
        self._expiry = None
        self._cache = OrderedDict()
        self._updating = False
        self.mode = "overview"
        self.page = 0
        self._target = (self.mode, self.page)
        if report.single:
            self.remove_item(self.matrix)
        self.update_buttons(self.mode, self.page)

    def start_expiry(self):
        self._expiry = asyncio.get_running_loop().call_later(LIFETIME, self.stop)

    def stop(self):
        super().stop()
        if self._expiry:
            self._expiry.cancel()
        self._cache.clear()
        self.report = None

    def update_buttons(self, mode, page):
        for button in (self.overview, self.matrix, self.entries):
            button.disabled = button.custom_id == mode
            button.style = (
                discord.ButtonStyle.primary if button.disabled else discord.ButtonStyle.secondary
            )
        self.back.disabled = page == 0
        self.forward.disabled = page + 1 >= pages(self.report, mode)

    async def attachment(self, mode, page):
        key = (mode, page)
        if key in self._cache:
            self._cache.move_to_end(key)
            data, alt = self._cache[key]
        else:
            data, alt = await asyncio.to_thread(_render_page, self.report, mode, page)
            if not self.is_finished():
                self._cache[key] = (data, alt)
                if len(self._cache) > CACHED_PAGES:
                    self._cache.popitem(last=False)
        # discord.File is single-use, even when returning to the same page.
        return discord.File(BytesIO(data), filename="spielausgaben.png", description=alt)

    async def interaction_check(self, interaction):
        if self.is_finished() or interaction.channel_id != self.channel_id:
            return False
        permissions = interaction.permissions
        if not (permissions.view_channel and permissions.read_message_history):
            await interaction.response.send_message(
                "Zum Blättern brauchst du Zugriff auf den Nachrichtenverlauf.", ephemeral=True
            )
            return False
        return True

    async def change(self, interaction, mode=None, delta=0):
        if self.is_finished():
            return
        # Apply clicks in arrival order, before any network wait. Only one callback
        # renders and uploads, skipping intermediate pages during bursts of clicks.
        if delta:
            mode, page = self._target
            page += delta
        else:
            page = 0
        target = mode, page
        if not 0 <= page < pages(self.report, mode) or target == self._target:
            await interaction.response.defer()
            return
        self._target = target
        if self._updating:
            await interaction.response.defer()
            return

        self._updating = True
        try:
            if target in self._cache:
                edit = interaction.response.edit_message
            else:
                await interaction.response.defer()
                edit = interaction.edit_original_response
            while not self.is_finished() and self._target != (self.mode, self.page):
                target = self._target
                attachment = await self.attachment(*target)
                if self.is_finished() or target != self._target:
                    continue
                self.update_buttons(*target)
                await edit(attachments=[attachment], view=self)
                self.mode, self.page = target
                edit = interaction.edit_original_response
        except discord.NotFound as exc:
            if exc.code == 10008:  # The report message was deleted.
                self.stop()
        finally:
            self._updating = False
            self._target = (self.mode, self.page)
            if not self.is_finished():
                self.update_buttons(self.mode, self.page)

    @discord.ui.button(label="Übersicht", custom_id="overview")
    async def overview(self, interaction, button):
        await self.change(interaction, "overview")

    @discord.ui.button(label="Spiele", custom_id="matrix")
    async def matrix(self, interaction, button):
        await self.change(interaction, "matrix")

    @discord.ui.button(label="Einträge", custom_id="entries")
    async def entries(self, interaction, button):
        await self.change(interaction, "entries")

    @discord.ui.button(label="◀")
    async def back(self, interaction, button):
        await self.change(interaction, delta=-1)

    @discord.ui.button(label="▶")
    async def forward(self, interaction, button):
        await self.change(interaction, delta=1)


class Expenses(commands.Cog):
    """Wertet Spielausgaben im jeweils aufgerufenen Textkanal aus."""

    def __init__(self, bot):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=680207336251, force_registration=True)
        self.config.register_guild(aliases={})
        self.active = set()

    async def red_get_data_for_user(self, *, user_id: int):
        return {}

    async def red_delete_data_for_user(self, **kwargs):
        """No user-specific data is persisted."""

    @commands.command()
    @commands.guild_only()
    @commands.guildowner_or_permissions(manage_guild=True)
    async def gamealias(self, ctx, alias: str, *, game: str):
        """Setzt eine Schreibweise fest, z. B. [p]gamealias CoC Clash of Clans. Ziel - entfernt sie."""
        word = key(alias)
        game = clean_label(game)
        if not word or len(alias) > 80 or len(game) > 80 or (game != "-" and not key(game)):
            await ctx.send("Bitte verwende Spielnamen mit 1–80 Zeichen.")
            return
        async with self.config.guild(ctx.guild).aliases() as aliases:
            if game == "-":
                aliases.pop(word, None)
            else:
                aliases[word] = game
        await ctx.tick()

    @commands.command()
    @commands.guild_only()
    @commands.cooldown(1, 15, commands.BucketType.user)
    async def compare(self, ctx, *, time_range: str = "alltime"):
        """Vergleicht alle mit Einträgen. Zeitraum z. B. 7d, 2026-03 oder 2026-03-01..2026-03-15."""
        await self.show(ctx, None, time_range)

    @commands.command()
    @commands.guild_only()
    @commands.cooldown(1, 15, commands.BucketType.user)
    async def broke(self, ctx, person: discord.Member, *, time_range: str = "alltime"):
        """Zeigt Spiele einer Person, z. B. [p]broke @Ada 30d."""
        await self.show(ctx, person.id, time_range)

    async def show(self, ctx, member_id, time_range):
        settings = self.config.guild(ctx.guild)
        channel = ctx.channel
        if not channel.permissions_for(ctx.author).read_message_history:
            await ctx.send("Du brauchst Zugriff auf den Nachrichtenverlauf.", delete_after=15)
            return
        perms = channel.permissions_for(ctx.me)
        if not perms.read_message_history or not perms.attach_files:
            await ctx.send(
                "Mir fehlen die Rechte für den Verlauf oder Dateianhänge.", delete_after=15
            )
            return
        try:
            period = parse_period(time_range, datetime.now(BERLIN).date())
        except ValueError as exc:
            await ctx.send(str(exc), delete_after=30)
            return
        if channel.id in self.active:
            await ctx.send("Es läuft bereits eine Auswertung. Bitte kurz warten.", delete_after=10)
            return
        self.active.add(channel.id)
        try:
            async with ctx.typing():
                entries = await collect(channel, period, member_id)
                if not entries:
                    await ctx.send(
                        "Keine passenden Einträge im Zeitraum gefunden.", delete_after=20
                    )
                    return
                report = await asyncio.to_thread(
                    summarize, entries, period, await settings.aliases(), member_id is not None
                )
                view = ReportView(report, channel.id)
                attachment = await view.attachment(view.mode, view.page)
                await ctx.send(
                    file=attachment, view=view, delete_after=LIFETIME, allowed_mentions=NO_PINGS
                )
                view.start_expiry()
                if perms.manage_messages:
                    with suppress(discord.HTTPException):
                        await ctx.message.delete()
        except discord.HTTPException:
            with suppress(discord.HTTPException):
                await ctx.send(
                    "Discord konnte die Auswertung nicht abschließen. Bitte später erneut versuchen.",
                    delete_after=20,
                )
        finally:
            self.active.discard(channel.id)
