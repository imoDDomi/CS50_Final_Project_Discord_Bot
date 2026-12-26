# SPDX-License-Identifier: MIT
from datetime import UTC, date, datetime

import pytest
from PIL import Image

from expenses.charts import money, pages, render, timeline
from expenses.data import Entry, Period, game_names, key, parse_line, parse_period, summarize
from scripts.examples import example

TODAY = date(2026, 12, 24)


@pytest.mark.parametrize(
    "line, expected",
    [
        (" 10€Fortnite  ", (1000, "Fortnite")),
        ("2.9 € Clash   of Clans", (290, "Clash of Clans")),
        ("0,01 € Title 2", (1, "Title 2")),
        ("NaN€ test", None),
        ("inf€ test", None),
        ("0 € test", None),
        ("-12€ test", None),
        ("5€ ", None),
        ("10.445€ test", None),
        ("8€ a 10€ b", None),
        ("9€   . ", None),
        ("ich habe 4 € bezahlt", None),
        ("9€" + "A" * 81, None),
    ],
)
def test_strict_line_parser(line, expected):
    assert parse_line(line) == expected


def test_normalization_and_minor_typos_are_independent_of_order():
    titles = [
        "Fortnite",
        "Fort nitE",
        "fort_nite",
        "Fórt-nité",
        "Fortntie",
        "clashofclans",
        "Clash of clan",
        "SpaceWar",
        "Space War",
        "Space Wra",
    ]
    names = game_names(titles, {})
    assert names == game_names(reversed(titles), {})
    assert set(names.values()) == {"Fortnite", "Clash of Clans", "Space War"}


def test_conservative_matching_and_override():
    titles = [
        "CS2",
        "CS3",
        "CS",
        "ABC",
        "ABD",
        "Far Cry 4",
        "Far Cry 5",
        "Hero II",
        "Hero III",
        "Fortnit",
        "CoC",
        "Musterabc",
        "Musterabd",
        "Musterabe",
    ]
    aliases = {
        "coc": "Clash of Clans",
        "fortnit": "Fortnit",
        "musterabc": "Musterabc",
        "musterabd": "Musterabd",
    }
    names = game_names(titles, aliases)
    assert names["coc"] == "Clash of Clans"
    assert all(names[key(t)] == t for t in titles if t != "CoC")


def test_cents_ids_and_calendar_days():
    report = summarize(
        [
            Entry(2, "Ada", TODAY, "Fortnite", 10),
            Entry(1, "Ada", TODAY, "Fort nitE", 20),
            Entry(1, "Old name", TODAY, "Valorant", 100000),
        ],
        Period(None, TODAY),
        {},
        False,
    )
    assert report.users == {1: 100020, 2: 10}
    assert report.names == {1: "#1 · Ada", 2: "#2 · Ada"}
    assert report.games["Fortnite"] == 30
    assert report.by_user[1]["Fortnite"] == 20
    assert money(report.total) == "1.000,30 €"
    assert report.start == report.end == TODAY


def test_dates_and_dst_are_inclusive():
    assert parse_period("ALLTIME", TODAY).after is None
    assert parse_period("2024-02", TODAY) == Period(date(2024, 2, 1), date(2024, 2, 29))
    assert parse_period("2026", TODAY) == Period(date(2026, 1, 1), TODAY)
    assert (
        parse_period("7", TODAY) == parse_period("7d", TODAY) == Period(date(2026, 12, 18), TODAY)
    )
    spring = parse_period("2026-03-29..2026-03-29", TODAY)
    assert spring.after == datetime(2026, 3, 28, 22, 59, 59, 999000, UTC)
    assert spring.before == datetime(2026, 3, 29, 22, tzinfo=UTC)
    autumn = parse_period("2026-10-25..2026-10-25", TODAY)
    assert autumn.after.hour == 21 and autumn.before.hour == 23


@pytest.mark.parametrize(
    "value",
    [
        "-5",
        "0",
        "0d",
        "2024-13",
        "tomorrow",
        "999999999",
        "2027",
        "2026-08-03..2026-01-03",
        "2023-02-29..2023-03-10",
    ],
)
def test_invalid_dates(value):
    with pytest.raises(ValueError, match="Zeitraum"):
        parse_period(value, TODAY)


@pytest.mark.parametrize("span", ["1d", "7d", "8d", "30d", "43d", "365d", "3600d"])
def test_timeline_preserves_totals_and_empty_windows(span):
    period = parse_period(span, TODAY)
    report = summarize(
        [Entry(1, "A", period.start, "Game", 50), Entry(2, "B", TODAY, "Game", 100)],
        period,
        {},
        False,
    )
    _, labels, buckets = timeline(report)
    assert len(labels) == len(buckets) <= 7
    assert buckets[0] and buckets[-1]
    assert sum(bucket.total() for bucket in buckets) == 150
    if len(labels) >= 3:
        assert not buckets[1]


def test_examples_and_large_reports_render_every_page():
    many = summarize(
        [Entry(i, "Long name" * 4, TODAY, "A" * 68 + str(i), 999999999 - i) for i in range(10)],
        Period(None, TODAY),
        {},
        False,
    )
    assert pages(many, "matrix") == 8
    assert pages(many, "overview") == pages(many, "entries") == 2
    for report in (many, example(), example(single=True)):
        for mode in ("overview", "matrix", "entries"):
            for i in range(pages(report, mode)):
                buffer = render(report, mode, i)
                assert len(buffer.getvalue()) < 1_000_000
                with Image.open(buffer) as img:
                    assert img.format == "PNG" and img.width == 1080 and img.height < 1600
                    img.verify()
    with pytest.raises(ValueError):
        render(many, page=2)
