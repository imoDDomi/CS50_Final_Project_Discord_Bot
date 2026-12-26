# SPDX-License-Identifier: MIT
"""Parse the channel's opt-in format and aggregate in integer cents."""

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from rapidfuzz import process
from rapidfuzz.distance import DamerauLevenshtein

BERLIN = ZoneInfo("Europe/Berlin")
DAY = timedelta(days=1)
PERIOD_HELP = "Zeitraum: alltime, 7d, 30, 2026, 2026-03 oder 2026-03-01..2026-03-15."
LINE = re.compile(r"([0-9]{1,7})(?:[,.]([0-9]{1,2}))?\s*€\s*([^€]{1,80})")
TITLES = (
    "Clash of Clans",
    "Clash Royale",
    "Fortnite",
    "Counter-Strike 2",
    "Valorant",
    "League of Legends",
    "Rocket League",
    "Genshin Impact",
    "World of Warcraft",
    "Minecraft",
    "Apex Legends",
    "Call of Duty",
    "Honkai: Star Rail",
    "Overwatch 2",
)


@dataclass(frozen=True)
class Period:
    start: date | None
    end: date

    @property
    def after(self) -> datetime | None:
        if self.start is None:
            return None
        # discord.py's after is exclusive and uses millisecond-resolution snowflakes.
        return datetime.combine(self.start, time.min, BERLIN).astimezone(UTC) - timedelta(
            milliseconds=1
        )

    @property
    def before(self) -> datetime:
        return datetime.combine(self.end + DAY, time.min, BERLIN).astimezone(UTC)


def parse_period(value: str, today: date) -> Period:
    """Calendar days in Berlin, inclusive at both ends. Bare four-digit years are reserved."""
    value = value.strip().casefold()
    if value == "alltime":
        return Period(None, today)
    try:
        if re.fullmatch(r"[12][0-9]{3}(-[0-9]{2})?", value):
            start = date.fromisoformat(value + ("-01" if "-" in value else "-01-01"))
            if "-" in value:
                end = (start.replace(day=28) + 4 * DAY).replace(day=1) - DAY
            else:
                end = start.replace(month=12, day=31)
        elif re.fullmatch(r"\d{4}-\d\d-\d\d\.\.\d{4}-\d\d-\d\d", value):
            start, end = map(date.fromisoformat, value.split(".."))
        elif re.fullmatch(r"[0-9]{1,5}d?", value):
            start = today - (int(value.removesuffix("d")) - 1) * DAY
            end = today
        else:
            raise ValueError
        if start > min(today, end) or start.year < 2015:
            raise ValueError
    except (ValueError, OverflowError):
        raise ValueError(PERIOD_HELP) from None
    return Period(start, min(end, today))


def key(title: str) -> str:
    decomposed = unicodedata.normalize("NFKD", title.casefold())
    return "".join(char for char in decomposed if char.isalnum())


def clean_label(title: str) -> str:
    return " ".join(
        "".join(c for c in title if not unicodedata.category(c).startswith("C")).split()
    )


def parse_line(line: str) -> tuple[int, str] | None:
    match = LINE.fullmatch(line.strip())
    if not match:
        return None
    euros, fraction, title = match.groups()
    cents = int(euros) * 100 + int((fraction or "").ljust(2, "0"))
    title = clean_label(title)
    if cents and key(title):
        return cents, title
    return None


def _signature(word: str) -> tuple[list[str], str]:
    # Keep numbered sequels and common Roman numerals distinct.
    roman = re.search(r"(?:viii|vii|iii|ii|iv|vi|ix|v)$", word)
    return re.findall(r"\d+", word), roman[0] if roman else ""


def game_names(titles, aliases: dict[str, str]) -> dict[str, str]:
    """Resolve spelling variants deterministically, without chaining near matches."""
    variants = defaultdict(Counter)
    for title in titles:
        variants[key(title)][title] += 1
    anchors = {key(t): t for t in (*TITLES, *aliases.values())}
    result = {}
    for word in sorted(variants, key=lambda w: (-variants[w].total(), w)):
        if word in aliases or word in anchors:
            result[word] = aliases.get(word) or anchors[word]
            continue
        if len(word) >= 5:
            hits = process.extract(
                word,
                anchors.keys(),
                scorer=DamerauLevenshtein.distance,
                score_cutoff=2 if len(word) >= 12 else 1,
                limit=2,
            )
            if hits and (len(hits) == 1 or hits[0][1] < hits[1][1]):
                candidate = hits[0][0]
                if len(candidate) >= 5 and _signature(word) == _signature(candidate):
                    result[word] = anchors[candidate]
                    continue
        # Prefer common, spaced, mixed-case spellings when a title is unknown.
        title = max(
            variants[word],
            key=lambda t: (variants[word][t], t.count(" "), not t.islower(), not t.isupper(), t),
        )
        anchors[word] = result[word] = title
    return result


@dataclass(frozen=True)
class Entry:
    user_id: int
    name: str
    day: date
    game: str
    cents: int


@dataclass
class Report:
    start: date
    end: date
    single: bool
    names: dict[int, str]
    games: Counter[str]
    users: Counter[int]
    by_user: dict[int, Counter[str]]
    by_day: dict[date, Counter[str]]
    entries: list[Entry]

    @property
    def total(self) -> int:
        return self.games.total()


def summarize(
    entries: list[Entry], period: Period, aliases: dict[str, str], single: bool
) -> Report:
    """Entries arrive newest first. Each ID keeps its most recent display name."""
    titles = game_names((e.game for e in entries), aliases)
    names = {}
    games, users = Counter(), Counter()
    by_user, by_day = defaultdict(Counter), defaultdict(Counter)
    resolved = []
    for e in entries:
        name = names.setdefault(e.user_id, clean_label(e.name) or str(e.user_id))
        game = titles[key(e.game)]
        users[e.user_id] += e.cents
        games[game] += e.cents
        by_user[e.user_id][game] += e.cents
        by_day[e.day][game] += e.cents
        resolved.append(Entry(e.user_id, name, e.day, game, e.cents))
    duplicates = Counter(n.casefold() for n in names.values())
    for i, user_id in enumerate(sorted(names), 1):
        if duplicates[names[user_id].casefold()] > 1:
            names[user_id] = f"#{i} · {names[user_id]}"
    return Report(
        period.start or min(by_day),
        period.end if period.start else max(by_day),
        single,
        names,
        games,
        users,
        dict(by_user),
        dict(by_day),
        resolved,
    )
