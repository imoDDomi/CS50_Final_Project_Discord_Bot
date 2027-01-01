# SPDX-License-Identifier: MIT
"""Regional digital releases from TMDB with availability, audio and IMDb ratings."""

import asyncio
import re
from dataclasses import dataclass, replace
from datetime import date
from time import monotonic

import aiohttp

from .availability import FOREIGN, Audio, Availability

TMDB = "https://api.themoviedb.org/3"
OMDB = "https://www.omdbapi.com/"
OFFERS = {
    "flatrate": "Abo",
    "free": "Kostenlos",
    "ads": "Mit Werbung",
    "rent": "Leihe",
    "buy": "Kauf",
}


class CatalogError(Exception):
    """Only contain safe messages. HTTP exceptions may include keys or search terms."""


@dataclass(frozen=True)
class Movie:
    id: int
    title: str
    year: str
    digital: date | None
    platforms: tuple[tuple[str, tuple[str, ...]], ...]
    runtime: int | None = None
    genres: tuple[str, ...] = ()
    fsk: str = ""
    poster: str = ""
    imdb_id: str = ""
    rating: str = ""
    trailer: tuple[str, str] | None = None
    region: str = "DE"
    audio: Audio = ()


def platforms(offers: dict) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Group identical access options, keeping each distinct service and add-on."""
    services = {
        label: {
            item["provider_name"].strip()
            for item in offers.get(key, [])
            if item.get("provider_name")
        }
        for key, label in OFFERS.items()
    }
    both = services["Leihe"] & services["Kauf"]
    if both:
        services["Leihe"] -= both
        services["Kauf"] -= both
        services["Leihe & Kauf"] = both
    return tuple(
        (label, tuple(sorted(names, key=str.casefold)))
        for label, names in services.items()
        if names
    )


def trailer(videos: dict) -> tuple[str, str] | None:
    candidates = [
        item
        for item in videos.get("results", [])
        if item.get("type") == "Trailer"
        and item.get("site") == "YouTube"
        and item.get("iso_639_1") in {"de", "en"}
        and re.fullmatch(r"[a-zA-Z0-9_-]{11}", item.get("key") or "")
    ]
    if candidates:
        best = max(candidates, key=lambda v: (v["iso_639_1"] == "de", bool(v.get("official"))))
        return best["iso_639_1"].upper(), best["key"]
    return None


def release_dates(data: dict, region: str) -> list:
    return [
        entry
        for country in data["release_dates"]["results"]
        if country.get("iso_3166_1") == region
        for entry in country["release_dates"]
    ]


def premiere(dates: list) -> date | None:
    # A later digital release (e.g. at another service) must not repeat a premiere.
    return min(
        (
            date.fromisoformat(d["release_date"][:10])
            for d in dates
            if d["type"] == 4 and d.get("release_date")
        ),
        default=None,
    )


def parse_movie(data: dict) -> Movie:
    dates = release_dates(data, "DE")
    fsk = next(
        (
            d["certification"]
            for d in dates
            if d.get("certification") in {"0", "6", "12", "16", "18"}
        ),
        "",
    )
    offers = (data["watch/providers"].get("results") or {}).get("DE", {})
    imdb_id = data.get("imdb_id") or ""
    poster = data.get("poster_path") or ""
    return Movie(
        id=int(data["id"]),
        title=data.get("title") or data["original_title"],
        year=(data.get("release_date") or "")[:4],
        digital=premiere(dates),
        platforms=platforms(offers),
        runtime=data.get("runtime"),
        genres=tuple(g["name"] for g in data.get("genres", []) if g.get("name")),
        fsk=fsk,
        poster=poster if re.fullmatch(r"/[\w-]+\.(?:jpg|png)", poster) else "",
        imdb_id=imdb_id if re.fullmatch(r"tt\d{7,}", imdb_id) else "",
        trailer=trailer(data.get("videos") or {}),
    )


@dataclass(frozen=True, repr=False)
class Keys:
    token: str
    api_key: str
    omdb: str
    movieofthenight: str = ""
    rapidapi: str = ""

    @classmethod
    async def read(cls, bot):
        tmdb = await bot.get_shared_api_tokens("tmdb")
        omdb = await bot.get_shared_api_tokens("omdb")
        audio = await bot.get_shared_api_tokens("movieofthenight")
        return cls(
            tmdb.get("token", ""),
            tmdb.get("api_key", ""),
            omdb.get("api_key", ""),
            audio.get("api_key", ""),
            audio.get("rapidapi_key", ""),
        )


class Catalog:
    """One per bot and set of keys. Guilds share a short-lived release snapshot."""

    def __init__(self, session: aiohttp.ClientSession, keys: Keys, *, audio_misses=None):
        self.session = session
        self.keys = keys
        self.availability = Availability(
            session, keys.movieofthenight, keys.rapidapi, store=audio_misses
        )
        self._missing_regions = set()
        self._missing_details = False
        self._lock = asyncio.Lock()
        self._requests = asyncio.Semaphore(4)
        self._snapshot = ()
        self._skipped = frozenset()
        self._range = None
        self._expires = 0.0
        self._ratings = {}
        self._omdb_retry = 0.0

    @property
    def omdb_failed(self):
        return monotonic() < self._omdb_retry

    @property
    def warning(self) -> str:
        if self.availability.warning:
            return f"Ausland unvollständig · Movie of the Night · {self.availability.warning}"
        if self._missing_regions:
            return "TMDB-Abfrage unvollständig für " + ", ".join(sorted(self._missing_regions))
        if self._missing_details:
            return "Einzelne Filme konnten bei TMDB nicht geprüft werden."
        return ""

    async def _get(self, path: str, **params) -> dict:
        headers = {}
        if path:
            url = TMDB + path
            params.setdefault("language", "de-DE")
            if self.keys.token:
                headers["Authorization"] = f"Bearer {self.keys.token}"
            else:
                params["api_key"] = self.keys.api_key
        else:
            url = OMDB
            params["apikey"] = self.keys.omdb
        try:
            async with (
                self._requests,
                self.session.get(
                    url, params=params, headers=headers, allow_redirects=False
                ) as response,
            ):
                if response.status in {401, 403}:
                    raise CatalogError("Zugang abgelehnt. Bitte den API-Schlüssel prüfen.")
                if response.status == 429:
                    raise CatalogError("API-Limit erreicht. Bitte später erneut versuchen.")
                if response.status == 404 and path.startswith("/movie/"):
                    return {}
                if response.status == 200:
                    data = await response.json(content_type=None)
                    if isinstance(data, dict):
                        return data
        except (aiohttp.ClientError, TimeoutError, ValueError):
            pass
        raise CatalogError("Filmdaten momentan nicht abrufbar. Bitte später erneut versuchen.")

    async def _rating(self, imdb_id: str) -> str:
        if not self.keys.omdb or not imdb_id:
            return ""
        now = monotonic()
        cached = self._ratings.get(imdb_id)
        if cached and cached[0] > now:
            return cached[1]
        if self.omdb_failed:
            return ""
        try:
            data = await self._get("", i=imdb_id)
            if data.get("Response") == "False" and data.get("Error") != "Movie not found!":
                raise CatalogError("OMDb ist nicht verfügbar.")
        except CatalogError:
            # Rating failures should never block delivery or exhaust an invalid key's quota.
            self._omdb_retry = now + 900
            return ""
        rating = str(data.get("imdbRating", ""))
        if not re.fullmatch(r"(?:[0-9](?:\.\d)?|10(?:\.0)?)", rating):
            rating = ""
        if len(self._ratings) >= 2000:
            self._ratings.clear()
        self._ratings[imdb_id] = (now + (86400 if rating else 3600), rating)
        return rating

    async def _match(self, movie: Movie, data: dict, period) -> Movie | None:
        if not period:
            return replace(movie, audio=await self.availability.lookup(movie.id))

        first, last = period
        starts = {}
        if movie.platforms and movie.digital and first <= movie.digital <= last:
            starts["DE"] = movie.digital
        if self.availability.enabled:
            for region in FOREIGN:
                digital = premiere(release_dates(data, region))
                if digital and first <= digital <= last:
                    starts[region] = digital
        if not starts:
            return None

        providers = data["watch/providers"].get("results") or {}
        # Always revisit release-day misses at the next daily run. Older, unlisted
        # titles can wait a little longer unless a new regional provider appears.
        unlisted = starts.keys().isdisjoint(providers) and max(starts.values()) < last
        audio = await self.availability.lookup(movie.id, unlisted_release=unlisted)
        # A German audio track in Canada cannot qualify a US digital release.
        eligible = {"DE", *(code for code, _ in audio)}
        matches = [region for region in starts if region in eligible]
        if not matches:
            return None
        # Prefer the most recent premiere. DE wins ties by insertion order.
        region = max(matches, key=starts.__getitem__)
        return replace(movie, digital=starts[region], region=region, audio=audio)

    async def _details(self, movie_id, period) -> Movie | None:
        data = await self._get(
            f"/movie/{movie_id}", append_to_response="release_dates,watch/providers,videos"
        )
        if not data or data.get("adult"):
            return None
        # A partial response can omit individual subrequests. Retry only the missing parts.
        for endpoint in ("release_dates", "watch/providers"):
            if not isinstance(data.get(endpoint), dict) or "results" not in data[endpoint]:
                result = await self._get(f"/movie/{movie_id}/{endpoint}")
                data[endpoint] = result or {"results": []}
        movie = await self._match(parse_movie(data), data, period)
        if movie is None:
            return None
        if not movie.trailer:
            try:
                videos = await self._get(f"/movie/{movie_id}/videos", language="en-US")
                movie = replace(movie, trailer=trailer(videos))
            except CatalogError:
                pass  # An optional English trailer must not block a release.
        return replace(movie, rating=await self._rating(movie.imdb_id))

    async def _movies(self, ids, period=None) -> tuple[Movie, ...]:
        async def fetch(mid):
            try:
                return await self._details(mid, period)
            except (CatalogError, ValueError, TypeError, KeyError, AttributeError):
                if period is None:
                    raise
                # One unavailable release must not suppress all other premieres today.
                self._missing_details = True
                return None

        items = []
        for i in range(0, len(ids), 4):
            batch = await asyncio.gather(*(fetch(mid) for mid in ids[i : i + 4]))
            items.extend(movie for movie in batch if movie)
        return tuple(items)

    async def search(self, query: str) -> tuple[Movie, ...]:
        data = await self._get("/search/movie", query=query, include_adult="false", region="DE")
        ids = [int(item["id"]) for item in data["results"] if not item.get("adult")]
        return await self._movies(ids[:5])

    async def _discover(self, region: str, first: date, today: date) -> list[int]:
        params = {
            "region": region,
            "with_release_type": 4,
            "include_adult": "false",
            "release_date.gte": first.isoformat(),
            "release_date.lte": today.isoformat(),
        }
        # JustWatch supplies the German offers. Foreign offers are verified separately.
        if region == "DE":
            params.update(watch_region=region, with_watch_monetization_types="|".join(OFFERS))
        ids = []
        for page in range(1, 501):
            data = await self._get("/discover/movie", page=page, **params)
            ids.extend(int(item["id"]) for item in data["results"] if not item.get("adult"))
            if page >= data["total_pages"]:
                break
        return ids

    async def releases(
        self, first: date, today: date, *, force=False, exclude: frozenset[int] = frozenset()
    ) -> tuple[Movie, ...]:
        async with self._lock:
            if (
                not force
                and self._range
                and self._range[0] <= first
                and self._range[1] == today
                and self._skipped.issubset(exclude)
                and monotonic() < self._expires
            ):
                return tuple(
                    m for m in self._snapshot if first <= m.digital and m.id not in exclude
                )
            self._missing_regions.clear()
            self._missing_details = False
            ids = dict.fromkeys(await self._discover("DE", first, today))
            if self.availability.enabled and not self.availability.blocked:
                for region in FOREIGN:
                    try:
                        ids.update(dict.fromkeys(await self._discover(region, first, today)))
                    except (CatalogError, KeyError, TypeError, ValueError):
                        self._missing_regions.add(region)
            # Automated checks need no detail, trailer or rating calls for past editions.
            # A manual week view or a different guild must still get the full result.
            async with self.availability.release_cache():
                movies = await self._movies(
                    [mid for mid in ids if mid not in exclude], (first, today)
                )
            self._skipped = exclude.intersection(ids)
            self._snapshot = tuple(
                sorted(movies, key=lambda m: (-m.digital.toordinal(), m.title.casefold(), m.id))
            )
            self._range = first, today
            # A partial response must not suppress a fresh check once the service recovers.
            self._expires = 0 if self.warning else monotonic() + self.availability.valid_for(ids)
            return self._snapshot
