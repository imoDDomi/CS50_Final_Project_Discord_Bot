# SPDX-License-Identifier: MIT
"""One scrollable Discord message for a release list or a search."""

from collections.abc import Iterable
from io import BytesIO
from typing import Literal

import discord

from .availability import COUNTRIES
from .catalog import Movie

NO_PINGS = discord.AllowedMentions.none()
TMDB_LOGO = (
    "https://www.themoviedb.org/assets/apple-touch-icon-"
    "57ed4b3b0450fd5e9a0c20f34e814b82adaa1085c79bdde2f00ca8787b63d2c4.png"
)
CREDIT = "TMDB  •  JustWatch  •  IMDb über OMDb  •  Tonspuren von Movie of the Night"
COLOUR = 0x22BBAD
MAX_EMBEDS = 10
MAX_DESCRIPTION = 4096
MAX_EMBED_TEXT = 6000


class AttachmentRequired(Exception):
    """Even a title-only list exceeds Discord’s message limits."""


def credits() -> discord.Embed:
    embed = discord.Embed(
        title="Über Movies",
        colour=COLOUR,
        description=(
            "[TMDB](https://www.themoviedb.org/) liefert Filmdaten, Poster und Trailerlinks.\n"
            "This product uses the TMDB API but is not endorsed or certified by TMDB.\n\n"
            "Deutsche Anbieter von [JustWatch](https://www.justwatch.com/de) über TMDB.\n"
            "Auslandsangebote und deutscher Ton von "
            "[Movie of the Night](https://www.movieofthenight.com/about/api). "
            "Der Zugriff aus Deutschland kann eingeschränkt sein.\n"
            "IMDb-Bewertungen stammen von [OMDb](https://www.omdbapi.com/) "
            "([CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)). "
            "Die Anzeige verwendet das deutsche Dezimalkomma."
        ),
    )
    return embed.set_thumbnail(url=TMDB_LOGO)


def _text(value: str) -> str:
    return discord.utils.escape_markdown(discord.utils.escape_mentions(" ".join(value.split())))


def _size(text: str) -> int:
    # Count two units for emoji outside the basic multilingual plane.
    return len(text.encode("utf-16-le")) // 2


def _title(movie: Movie) -> str:
    title = " ".join(movie.title.split())
    return f"{title} ({movie.year})" if movie.year.isdigit() else title


def _index(movie: Movie) -> str:
    title = _text(_title(movie))
    if movie.audio:
        title += " · 🔊 " + " ".join(COUNTRIES[code][0] for code, _ in movie.audio)
    return title


def _facts(movie: Movie, *, linked: bool, compact: bool) -> str:
    stars = f"IMDb {movie.rating.replace('.', ',')}/10" if movie.rating else "IMDb –"
    if linked and movie.imdb_id:
        stars = f"[{stars}](https://www.imdb.com/title/{movie.imdb_id}/)"
    facts = ["⭐ " + stars]
    if movie.runtime:
        hours, minutes = divmod(movie.runtime, 60)
        if compact or not hours:
            facts.append(f"{movie.runtime} Min.")
        else:
            facts.append(f"{hours} Std. {minutes:02} Min.")
    if movie.fsk:
        facts.append(f"FSK {movie.fsk}")
    return " · ".join(facts)


def _offers(movie: Movie, *, plain=False) -> str:
    if not movie.platforms and not movie.audio:
        return "Für Deutschland ist aktuell kein Anbieter gelistet."
    lines = []
    if movie.audio:
        lines.append("🇩🇪 Deutschland" if movie.platforms else "🇩🇪 Kein Anbieter bei TMDB gelistet")
    for label, names in movie.platforms:
        providers = " · ".join(names)
        lines.append(f"{label}  {providers}" if plain else f"**{label}**  {_text(providers)}")
    if movie.audio:
        label = "Deutsche Tonspur bestätigt"
        lines.append(label if plain else f"🔊 **{label}**")
        markets = {}
        for region, names in movie.audio:
            markets.setdefault(names, []).append(COUNTRIES[region])
        for names, countries in markets.items():
            providers = " · ".join(names)
            if plain:
                regions = ", ".join(country for _, country in countries)
                lines.append(f"{regions}  {providers}")
            else:
                regions = " · ".join(f"{flag} **{country}**" for flag, country in countries)
                separator = "\n" if len(countries) > 1 else "  "
                lines.append(regions + separator + _text(providers))
    return "\n".join(lines)


def _links(movie: Movie) -> list[tuple[str, str]]:
    links = []
    if movie.trailer:
        lang, key = movie.trailer
        links.append((f"▶ Trailer {lang}", f"https://youtu.be/{key}"))
    label = f"Angebote {movie.region}" if movie.audio else "Angebote"
    links.append(
        (label, f"https://www.themoviedb.org/movie/{movie.id}/watch?locale={movie.region}")
    )
    return links


def _body(movie: Movie, *, compact=False, links: Literal["all", "trailer", "none"] = "all") -> str:
    lines = [_facts(movie, linked=links == "all", compact=compact)]
    if movie.genres:
        lines.append(_text(" · ".join(movie.genres)))
    if compact:
        title = f"**{_text(_title(movie))}**"
        if movie.digital:
            region = f"{movie.region} " if movie.audio else ""
            title += f" · {region}{movie.digital:%d.%m.%Y}"
        lines = [title, " · ".join(lines)]
    elif movie.digital:
        lines.append(f"Digitalstart · {COUNTRIES[movie.region][1]} · {movie.digital:%d.%m.%Y}")
    lines.append(_offers(movie))
    if links == "all":
        lines.append(" · ".join(f"[{label}]({url})" for label, url in _links(movie)))
    elif links == "trailer" and movie.trailer:
        label, url = _links(movie)[0]
        lines[0] += f" · [{label}]({url})"
    return "\n".join(lines)


def _cards(movies: tuple[Movie, ...]) -> list[discord.Embed]:
    # Discord only displays the first embed for each URL.
    if len(movies) > MAX_EMBEDS or len({m.id for m in movies}) != len(movies):
        return []
    cards = []
    remaining = MAX_EMBED_TEXT - _size(CREDIT)
    for movie in movies:
        title, body = _text(_title(movie)), _body(movie)
        remaining -= _size(title) + _size(body)
        if _size(title) > 256 or _size(body) > MAX_DESCRIPTION or remaining < 0:
            return []
        embed = discord.Embed(
            title=title,
            description=body,
            colour=COLOUR,
            url=f"https://www.themoviedb.org/movie/{movie.id}",
        )
        if movie.poster:
            embed.set_thumbnail(url="https://image.tmdb.org/t/p/w185" + movie.poster)
        cards.append(embed)
    return cards


def _grouped(entries: Iterable[str], separator="\n\n") -> list[discord.Embed]:
    """Keep film entries intact. An empty result asks for a denser format."""
    embeds = []
    remaining = MAX_EMBED_TEXT - _size(CREDIT)
    block = []
    length = 0
    for entry in entries:
        size = _size(entry)
        if size > MAX_DESCRIPTION:
            return []
        if block and length + len(separator) + size > MAX_DESCRIPTION:
            embeds.append(discord.Embed(description=separator.join(block), colour=COLOUR))
            block = []
            length = 0
        cost = size + (len(separator) if block else 0)
        remaining -= cost
        if remaining < 0:
            return []
        block.append(entry)
        length += cost
    if block:
        embeds.append(discord.Embed(description=separator.join(block), colour=COLOUR))
    return embeds


def _full_list(heading: str, movies: tuple[Movie, ...]) -> discord.File:
    sections = [
        heading,
        CREDIT,
        "OMDb · https://www.omdbapi.com/ · CC BY-NC 4.0 · https://creativecommons.org/licenses/by-nc/4.0/",
    ]
    for number, movie in enumerate(movies, 1):
        lines = [f"{number}. {_title(movie)}", _facts(movie, linked=False, compact=True)]
        if movie.digital:
            lines.append(f"Digitalstart · {COUNTRIES[movie.region][1]} · {movie.digital:%d.%m.%Y}")
        if movie.genres:
            lines.append(", ".join(movie.genres))
        lines.append(_offers(movie, plain=True))
        if movie.imdb_id:
            lines.append(f"IMDb  https://www.imdb.com/title/{movie.imdb_id}/")
        lines.extend(f"{label}  {url}" for label, url in _links(movie))
        sections.append("\n".join(lines))
    return discord.File(BytesIO("\n\n".join(sections).encode("utf-8")), filename="Filmliste.txt")


def film_list(heading: str, movies: tuple[Movie, ...], *, attach_files: bool) -> dict:
    """Build one post, reducing detail before ever dropping a film from the overview."""
    count = len(movies)
    summary = "1 Film" if count == 1 else f"{count} Filme"
    scope = "Deutschland"
    if any(m.audio for m in movies):
        scope = "Deutschland · 🔊 Ausland mit deutschem Ton"
    payload = {
        "content": f"## 🎬 {heading}\n{scope}  ·  {summary}",
        "allowed_mentions": NO_PINGS,
    }
    embeds = _cards(movies) or _grouped(_body(m, compact=True) for m in movies)
    if not embeds:
        embeds = (
            _grouped(_body(m, compact=True, links="trailer") for m in movies)
            or _grouped(_body(m, compact=True, links="none") for m in movies)
            or _grouped(f"**{_text(_title(m))}**\n{_offers(m)}" for m in movies)
            or _grouped((_index(m) for m in movies), separator="\n")
            or _grouped((_text(_title(m)) for m in movies), separator="\n")
            or _grouped((_text(m.title) for m in movies), separator="\n")
        )
        if attach_files:
            payload["file"] = _full_list(heading, movies)
            payload["content"] += "\nAlle Filme mit Details und Links stehen in der Filmliste.txt."
        elif embeds:
            payload["content"] += "\nFür alle Details brauche ich „Dateien anhängen“."
        else:
            raise AttachmentRequired("Für diese Filmliste brauche ich „Dateien anhängen“.")
    if embeds:
        embeds[-1].set_footer(text=CREDIT)
        payload["embeds"] = embeds
    else:
        payload["content"] += f"\n{CREDIT}"
    return payload
