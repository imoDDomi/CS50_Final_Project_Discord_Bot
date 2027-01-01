# SPDX-License-Identifier: MIT
"""Look up confirmed German audio per streaming option, across all watched countries."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from math import inf
from time import time

import aiohttp

DIRECT = "https://api.movieofthenight.com/v4"
RAPID = "https://streaming-availability.p.rapidapi.com"
COUNTRIES = {
    "DE": ("🇩🇪", "Deutschland"),
    "AT": ("🇦🇹", "Österreich"),
    "CH": ("🇨🇭", "Schweiz"),
    "US": ("🇺🇸", "USA"),
    "GB": ("🇬🇧", "Großbritannien"),
    "CA": ("🇨🇦", "Kanada"),
    "AU": ("🇦🇺", "Australien"),
}
FOREIGN = tuple(code for code in COUNTRIES if code != "DE")
Audio = tuple[tuple[str, tuple[str, ...]], ...]
MISS_TTL = 36 * 3600


def _german(track) -> bool:
    language = track.get("language") if isinstance(track, dict) else None
    if not isinstance(language, str):
        return False
    return language.lower().replace("_", "-").split("-")[0] in {"deu", "ger", "de"}


def _service(option: dict) -> str:
    service = option.get("service")
    name = service.get("name") if isinstance(service, dict) else None
    if not isinstance(name, str) or not name.strip():
        return ""
    name = " ".join(name.split())
    extra = option.get("addon")
    addon = extra.get("name") if isinstance(extra, dict) else None
    if isinstance(addon, str) and addon.strip():
        return f"{' '.join(addon.split())} (über {name})"
    return "" if option.get("type") == "addon" else name


def german_audio(options: dict, now: float) -> tuple[Audio, float]:
    """Keep the exact service/territory pairing. Subtitles are deliberately ignored."""
    groups = []
    expires = inf
    for code in FOREIGN:
        names = set()
        offers = options.get(code.lower())
        if not isinstance(offers, list):
            continue
        for option in offers:
            tracks = option.get("audios") if isinstance(option, dict) else None
            if not isinstance(tracks, list) or not any(_german(track) for track in tracks):
                continue
            start, end = option.get("availableSince"), option.get("expiresOn")
            if any(v is not None and not isinstance(v, (int, float)) for v in (start, end)):
                continue
            if end is not None and end <= now:
                continue
            if start and start > now:
                expires = min(expires, start)
                continue
            name = _service(option)
            if name:
                names.add(name)
                if end:
                    expires = min(expires, end)
        if names:
            groups.append((code, tuple(sorted(names, key=str.casefold))))
    return tuple(groups), expires


class Availability:
    """One global lookup per TMDB film, shared by commands and guilds."""

    def __init__(self, session, direct: str, rapid: str, *, store=None):
        self.session = session
        self.enabled = bool(direct or rapid)
        self._base = DIRECT if direct else RAPID
        self._headers = {"X-API-Key": direct} if direct else {"X-RapidAPI-Key": rapid}
        self._cache = {}
        self._store = store
        self._misses = {}
        self._locks = [asyncio.Lock() for _ in range(32)]
        self._requests = asyncio.Semaphore(3)
        self._retry = 0.0
        self._partial_until = 0.0
        self._error = ""
        self._remaining = None
        self._reset = 0.0

    @property
    def blocked(self) -> str:
        if self._remaining == 0 and self._reset > time():
            return "Kontingent aufgebraucht."
        return self._error if self._retry > time() else ""

    @property
    def warning(self) -> str:
        if not self.blocked and self._partial_until > time():
            return "Einzelne Tonspuren konnten nicht geprüft werden."
        return self.blocked

    def valid_for(self, movie_ids) -> float:
        """A cached release list must never outlive a reported change of availability."""
        now = time()
        end = now + 900
        for mid in movie_ids:
            if mid in self._cache:
                end = min(end, self._cache[mid][0])
        return end - now

    @property
    def status(self) -> str:
        if not self.enabled:
            return "aus · nur Deutschland"
        if self.warning:
            return self.warning
        if self._remaining is not None and self._reset > time():
            unit = "Abruf" if self._remaining == 1 else "Abrufe"
            return f"aktiv · {self._remaining} {unit} übrig"
        return "eingerichtet"

    def _quota(self, headers):
        try:
            limit = int(headers["X-Quota-Granted"])
            used = int(headers["X-Quota-Used"])
            reset = datetime.fromisoformat(headers["X-Quota-Reset"]).timestamp()
        except (KeyError, ValueError, TypeError, OverflowError, OSError):
            return
        remaining = max(limit - used, 0)
        if reset == self._reset and self._remaining is not None:
            # Concurrent responses can arrive out of order.
            remaining = min(remaining, self._remaining)
        self._remaining, self._reset = remaining, reset

    @asynccontextmanager
    async def release_cache(self):
        """Only release misses survive a reload. Never persist search results or raw responses."""
        before = await self._store() if self._store is not None else self._misses
        now = time()
        self._misses = {mid: end for mid, end in before.items() if end > now and self.enabled}
        try:
            yield
        finally:
            if self._store is not None and self._misses != before:
                await self._store.set(self._misses)

    async def _fetch(self, movie_id: int) -> dict | None:
        async with self.session.get(
            f"{self._base}/shows/movie/{movie_id}",
            headers=self._headers,
            allow_redirects=False,
        ) as response:
            self._quota(response.headers)
            if response.status == 404:
                return None
            if response.status != 200:
                if response.status in (401, 403):
                    self._error = "Zugang abgelehnt. API-Schlüssel prüfen."
                elif response.status == 429:
                    self._error = "API-Limit erreicht."
                else:
                    self._error = "Dienst momentan nicht erreichbar."
                self._retry = time() + 900
                return None
            data = await response.json(content_type=None)
            if (
                data.get("showType") != "movie"
                or data.get("tmdbId") != f"movie/{movie_id}"
                or not isinstance(data.get("streamingOptions"), dict)
            ):
                raise ValueError
            return data["streamingOptions"]

    async def lookup(self, movie_id: int, *, unlisted_release: bool = False) -> Audio:
        if not self.enabled:
            return ()
        async with self._locks[movie_id % len(self._locks)]:
            now = time()
            key = str(movie_id)
            cached = self._cache.get(movie_id)
            if cached and cached[0] > now:
                return cached[1]
            # Only skip previously known titles with neither audio nor a regional
            # listing. A new TMDB provider or an explicit title search bypasses this.
            if unlisted_release and self._misses.get(key, 0) > now:
                return ()
            async with self._requests:
                if self.blocked:
                    return ()
                try:
                    options = await self._fetch(movie_id)
                    groups, next_change = german_audio(options or {}, now)
                except (ValueError, TypeError, AttributeError):
                    self._partial_until = time() + 900
                    return ()
                except (aiohttp.ClientError, TimeoutError):
                    self._error = "Dienst momentan nicht verfügbar."
                    self._retry = time() + 900
                    return ()
            if groups:
                self._misses.pop(key, None)
                expires = min(next_change, now + 86400)
            else:
                if options is not None and unlisted_release and next_change == inf:
                    self._misses[key] = int(now) + MISS_TTL
                expires = min(next_change, now + 900)
            if len(self._cache) >= 2000:
                self._cache.pop(next(iter(self._cache)))
            self._cache[movie_id] = (expires, groups)
            return groups
