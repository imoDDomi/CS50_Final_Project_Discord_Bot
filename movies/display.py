# SPDX-License-Identifier: MIT
"""Compact film cards. A page is one Discord message, including the daily edition."""

from contextlib import suppress

import discord

from .catalog import Movie

NO_PINGS = discord.AllowedMentions.none()
TMDB_LOGO = (
    "https://www.themoviedb.org/assets/apple-touch-icon-"
    "57ed4b3b0450fd5e9a0c20f34e814b82adaa1085c79bdde2f00ca8787b63d2c4.png"
)
CREDIT = "Filmdaten von TMDB  •  Anbieter von JustWatch  •  IMDb über OMDb"


def credits() -> discord.Embed:
    embed = discord.Embed(
        title="Über Movies",
        colour=0x22BBAD,
        description=(
            "[TMDB](https://www.themoviedb.org/) liefert Filmdaten, Poster und Trailerlinks.\n"
            "This product uses the TMDB API but is not endorsed or certified by TMDB.\n\n"
            "Die Plattformen stammen von [JustWatch](https://www.justwatch.com/de) über TMDB.\n"
            "IMDb-Bewertungen stammen von [OMDb](https://www.omdbapi.com/) "
            "([CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)). "
            "Die Anzeige verwendet das deutsche Dezimalkomma."
        ),
    )
    return embed.set_thumbnail(url=TMDB_LOGO)


def _text(value: str, limit: int) -> str:
    value = " ".join(value.split())
    escaped = discord.utils.escape_markdown(discord.utils.escape_mentions(value))
    return escaped if len(escaped) <= limit else escaped[: limit - 1] + "…"


def _cards(movie: Movie):
    title = _text(movie.title, 220)
    if movie.year.isdigit():
        title += f" ({movie.year})"
    tmdb = f"https://www.themoviedb.org/movie/{movie.id}"
    stars = f"IMDb {movie.rating.replace('.', ',')}/10" if movie.rating else "IMDb –"
    if movie.imdb_id:
        stars = f"[{stars}](https://www.imdb.com/title/{movie.imdb_id}/)"
    facts = ["⭐ " + stars]
    if movie.runtime:
        hours, minutes = divmod(movie.runtime, 60)
        facts.append(f"{hours} Std. {minutes:02} Min." if hours else f"{minutes} Min.")
    if movie.fsk:
        facts.append(f"FSK {movie.fsk}")
    lines = ["  ·  ".join(facts)]
    if movie.genres:
        lines.append(_text(" · ".join(movie.genres), 180))
    if movie.digital:
        lines.append(f"Digitalstart in Deutschland am {movie.digital:%d.%m.%Y}")

    links = []
    if movie.trailer:
        lang, key = movie.trailer
        links.append(f"[▶ Trailer {lang}](https://www.youtube.com/watch?v={key})")
    links.append(f"[Angebote ansehen]({tmdb}/watch?locale=DE)")
    offers = []
    for label, names in movie.platforms:
        heading = f"**{label}**  "
        part = ""
        for name in names:
            name = _text(name, 120)
            if len(part) + len(name) > 800:
                offers.append(heading + part)
                part = ""
            part += (" · " if part else "") + name
        offers.append(heading + part)
    if not offers:
        offers.append("Für Deutschland ist aktuell kein Anbieter gelistet.")

    # Keep every service visible, even for unusually long catalogues.
    while offers:
        body = [*lines, ""]
        while offers and len("\n".join(body)) + len(offers[0]) < 3600:
            body.append(offers.pop(0))
        body.extend(("", "  ·  ".join(links)))
        embed = discord.Embed(title=title, url=tmdb, colour=0x22BBAD, description="\n".join(body))
        if movie.poster:
            embed.set_thumbnail(url="https://image.tmdb.org/t/p/w185" + movie.poster)
        yield embed


def pages(movies: tuple[Movie, ...]) -> list[list[discord.Embed]]:
    result = []
    page = []
    for movie in movies:
        for index, card in enumerate(_cards(movie)):
            # Discord counts the combined text of all embeds towards its 6,000 limit.
            if page and (index or len(page) == 3 or sum(map(len, page)) + len(card) > 5800):
                result.append(page)
                page = []
            page.append(card)
    if page:
        result.append(page)
    for page in result:
        page[-1].set_footer(text=CREDIT)
    return result


class FilmList(discord.ui.View):
    def __init__(self, heading: str, movies: tuple[Movie, ...], *, daily=False):
        super().__init__(timeout=86400 if daily else 1800)
        self.heading = heading
        self.movies = movies
        self.pages = pages(movies)
        self.index = 0
        self.message = None

    def payload(self):
        count = len(self.movies)
        summary = f"{count} Film" if count == 1 else f"{count} Filme"
        multiple = len(self.pages) > 1
        self.previous.disabled = self.index == 0
        self.next.disabled = self.index == len(self.pages) - 1
        if multiple:
            summary += f"  ·  Seite {self.index + 1}/{len(self.pages)}"
        return {
            "content": f"## 🎬 {self.heading}\nDeutschland  ·  {summary}",
            "embeds": self.pages[self.index],
            "view": self if multiple else None,
            "allowed_mentions": NO_PINGS,
        }

    async def interaction_check(self, interaction):
        perms = interaction.permissions
        if not (perms.view_channel and perms.read_message_history):
            await interaction.response.send_message(
                "Zum Blättern brauchst du Zugriff auf den Nachrichtenverlauf.", ephemeral=True
            )
            return False
        return not self.is_finished()

    async def on_timeout(self):
        if self.message:
            with suppress(discord.HTTPException):
                await self.message.edit(view=None)

    async def _change(self, interaction, delta):
        if not 0 <= self.index + delta < len(self.pages):
            await interaction.response.defer()
            return
        self.index += delta
        await interaction.response.edit_message(**self.payload())

    @discord.ui.button(label="Zurück", emoji="◀")
    async def previous(self, interaction, button):
        await self._change(interaction, -1)

    @discord.ui.button(label="Weiter", emoji="▶", style=discord.ButtonStyle.primary)
    async def next(self, interaction, button):
        await self._change(interaction, 1)
