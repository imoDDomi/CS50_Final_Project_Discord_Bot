# SPDX-License-Identifier: MIT
"""Recreate the README graphics from entirely fictional entries with python -m scripts.examples."""

from datetime import date
from pathlib import Path

from expenses.charts import render
from expenses.data import Entry, Period, summarize

SAMPLE = [
    (1, "Mira", 12, "Fortnite", 2000),
    (2, "Nico", 12, "Clash of Clans", 1799),
    (3, "Jules", 13, "Valorant", 3000),
    (4, "Luca", 13, "Fortnite", 1850),
    (1, "Mira", 14, "Valorant", 1500),
    (2, "Nico", 14, "Fortnite", 2600),
    (1, "Mira", 15, "clashofclans", 2200),
    (3, "Jules", 15, "Fortnite", 1200),
    (1, "Mira", 15, "Rocket League", 1400),
    (4, "Luca", 16, "RocketLeague", 950),
    (2, "Nico", 17, "Valorant", 2200),
    (1, "Mira", 17, "Fortntie", 1599),
    (2, "Nico", 18, "rocket league", 1000),
    (3, "Jules", 18, "Clash of Clans", 1150),
]


def example(single=False):
    entries = [
        Entry(uid, name, date(2026, 10, day), game, amount)
        for uid, name, day, game, amount in reversed(SAMPLE)
        if not single or uid == 1
    ]
    return summarize(entries, Period(date(2026, 10, 12), date(2026, 10, 18)), {}, single)


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "docs" / "images"
    folder.mkdir(exist_ok=True, parents=True)
    for name, mode in (("compare", "overview"), ("broke", "overview"), ("games", "matrix")):
        (folder / f"{name}.png").write_bytes(render(example(name == "broke"), mode).getvalue())
