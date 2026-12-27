# SPDX-License-Identifier: MIT
"""Owner-only setup for the shared Reddit service in Red."""

import logging
import re
import sys

import discord
from redbot.core.utils.views import SetApiModal

from .api import ApiService

REDDIT = ApiService("reddit", ("client_id", "client_secret", "user_agent"), legacy_env=True)
log = logging.getLogger("red.memes")


def user_agent(username: str) -> str:
    return f"{sys.platform}:de.imoddomi.redbot.memes:v1.0 (by /u/{username})"


async def _is_owner(interaction: discord.Interaction) -> bool:
    if await interaction.client.is_owner(interaction.user):
        return True
    await interaction.response.send_message(
        "Nur der Bot-Owner kann diesen Zugang einrichten.", ephemeral=True
    )
    return False


class RedditForm(discord.ui.Modal, title="Reddit einrichten"):
    """Keep secrets out of chat and construct the space-separated User-Agent locally."""

    def __init__(self, prefix: str):
        super().__init__(timeout=300)
        self.prefix = prefix
        self.client_id = self._field("Client-ID", max_length=256)
        self.client_secret = self._field("Client-Secret", max_length=512)
        self.username = self._field("Dein Reddit-Name", placeholder="u/DeinName", max_length=23)

    def _field(self, label, **kwargs):
        if hasattr(discord.ui, "Label"):
            field = discord.ui.TextInput(**kwargs)
            self.add_item(discord.ui.Label(text=label, component=field))
        else:  # Red 3.5.20 uses discord.py 2.5.
            field = discord.ui.TextInput(label=label, **kwargs)
            self.add_item(field)
        return field

    async def on_submit(self, interaction: discord.Interaction):
        if not await _is_owner(interaction):
            return
        client_id = self.client_id.value.strip()
        secret = self.client_secret.value.strip()
        username = re.fullmatch(r"(?:/?u/)?([A-Za-z0-9_-]{1,20})", self.username.value.strip())
        if not username or not all(re.fullmatch(r"\S+", value) for value in (client_id, secret)):
            await interaction.response.send_message(
                "Prüfe Client-ID, Client-Secret und Reddit-Namen. Bitte öffne das Formular erneut.",
                ephemeral=True,
            )
            return
        await interaction.client.set_shared_api_tokens(
            REDDIT.name,
            client_id=client_id,
            client_secret=secret,
            user_agent=user_agent(username[1]),
        )
        await interaction.response.send_message(
            "Reddit in Red gespeichert. Memes übernimmt die Daten automatisch. "
            f"Teste den Zugang mit `{self.prefix}post memes` in einem Serverkanal.",
            ephemeral=True,
        )

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        # Exception messages from the storage driver can contain submitted values.
        log.warning("Reddit-Einrichtung fehlgeschlagen (%s).", type(error).__name__)
        if not interaction.response.is_done():
            await interaction.response.send_message(
                f"Speichern konnte nicht bestätigt werden. Prüfe den Status mit `{self.prefix}memeapi`.",
                ephemeral=True,
            )


class ApiSetup(discord.ui.View):
    def __init__(self, prefix: str):
        super().__init__(timeout=180)
        self.prefix = prefix

    @discord.ui.button(label="Reddit einrichten", style=discord.ButtonStyle.primary)
    async def setup_reddit(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await _is_owner(interaction):
            await interaction.response.send_modal(RedditForm(self.prefix))

    @discord.ui.button(label="Weitere API einrichten")
    async def setup_other(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await _is_owner(interaction):
            await interaction.response.send_modal(SetApiModal())
