# SPDX-License-Identifier: MIT
"""Fixed-width, zoomable Discord attachments. All rendering is local and headless."""

from collections import Counter
from functools import lru_cache
from importlib.util import find_spec
from io import BytesIO
from math import ceil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .data import DAY, Report

WIDTH, PAD = 1080, 60
RIGHT = WIDTH - PAD
BG, TRACK, LINE = "#101523", "#242d40", "#303a50"
WHITE, MUTED = "#f6f8ff", "#b2bfd7"
MINT, PURPLE, GOLD, PINK, BLUE, OTHER = COLORS = (
    "#50ebcc",
    "#a893ff",
    "#ffc465",
    "#ff8ba6",
    "#6dbaff",
    "#92a0b7",
)
FONT_DIR = Path(find_spec("matplotlib").origin).parent / "mpl-data" / "fonts" / "ttf"
MONTHS = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
RANKS, COLUMNS, GAMES, ENTRIES = 6, 3, 7, 8


def money(cents: int) -> str:
    euros, rest = divmod(cents, 100)
    number = f"{euros:,}".replace(",", ".")
    return f"{number},{rest:02} €" if rest else f"{number} €"


def pages(report: Report, mode: str) -> int:
    if mode == "matrix":
        return ceil(len(report.games) / GAMES) * ceil(len(report.users) / COLUMNS)
    if mode == "entries":
        return ceil(len(report.entries) / ENTRIES)
    return ceil(len(report.games if report.single else report.users) / RANKS)


def _matrix_slice(r, page):
    game_page, user_page = divmod(page, ceil(len(r.users) / COLUMNS))
    users = r.users.most_common()[user_page * COLUMNS : (user_page + 1) * COLUMNS]
    games = r.games.most_common()[game_page * GAMES : (game_page + 1) * GAMES]
    return users, games


def describe(r: Report, mode: str, page: int) -> str:
    """Include full labels for the current page in Discord's alt text."""
    title = next(iter(r.names.values())) if r.single else "Alle Personen"
    lines = [f"{title} · {r.start:%d.%m.%Y} – {r.end:%d.%m.%Y} · {money(r.total)}"]
    if mode == "entries":
        for item in r.entries[page * ENTRIES : (page + 1) * ENTRIES]:
            lines.append(
                f"{item.day:%d.%m.%y} · {r.names[item.user_id]} · {item.game} · {money(item.cents)}"
            )
    elif mode == "matrix":
        users, games = _matrix_slice(r, page)
        lines.append(" / ".join(r.names[u] for u, _ in users))
        for game, _ in games:
            values = " / ".join(money(r.by_user[u][game]) for u, _ in users)
            lines.append(f"{game} · {values}")
    else:
        rows = (r.games if r.single else r.users).most_common()
        for item, amount in rows[page * RANKS : (page + 1) * RANKS]:
            lines.append(f"{item if r.single else r.names[item]} · {money(amount)}")
        unit, labels, buckets = timeline(r)
        lines.append(f"Verlauf je {unit}")
        lines.extend(f"{label} · {money(b.total())}" for label, b in zip(labels, buckets))
    description = "\n".join(lines)
    return description if len(description) <= 1024 else description[:1023] + "…"


def timeline(report: Report) -> tuple[str, list[str], list[Counter]]:
    start, end = report.start, report.end
    days = (end - start).days + 1
    if days <= 42:
        step = 1 if days <= 7 else 7
        unit = "Tag" if step == 1 else "7 Tage"
        labels = [(start + i * DAY).strftime("%d.%m.") for i in range(0, days, step)]

        def index(day):
            return (day - start).days // step
    else:
        first = start.year * 12 + start.month - 1
        months = end.year * 12 + end.month - first
        step = ceil(months / 7)
        unit = "Monat" if step == 1 else f"{step} Monate"
        labels = [
            f"{MONTHS[m % 12]} {(m // 12) % 100:02d}" for m in range(first, first + months, step)
        ]

        def index(day):
            return (day.year * 12 + day.month - 1 - first) // step

    buckets = [Counter() for _ in labels]
    for day, amounts in report.by_day.items():
        buckets[index(day)].update(amounts)
    return unit, labels, buckets


@lru_cache(maxsize=40)
def font(size, bold):
    family = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / family), size)


@lru_cache(maxsize=1)
def banner():
    """A small original arcade motif. Cache only the background, never user data."""
    glow = Image.radial_gradient("L").resize((1590, 1100)).crop((0, 458, WIDTH, 768))
    top = ImageOps.colorize(glow, "#443981", BG, whitepoint=120)
    image = Image.new("RGB", (WIDTH, 310), BG)
    image.paste(
        top,
        mask=Image.linear_gradient("L").resize(image.size).point(lambda i: min(255, (255 - i) * 2)),
    )
    art = Image.new("RGBA", (780, 490))
    draw = ImageDraw.Draw(art)
    # Tilted gamepad, with an offset shadow and a bright rim.
    pad = Image.new("RGBA", (600, 390))
    p = ImageDraw.Draw(pad)
    for offset, color in [(26, "#191932"), (16, "#7871db"), (0, "#cbc4ff")]:
        p.rounded_rectangle((62, 50 + offset, 538, 270 + offset), 100, fill=color)
        for flipped in (False, True):
            points = [(64, 124), (22, 267), (128, 330), (215, 260), (160, 140)]
            p.polygon([(600 - x if flipped else x, y + offset) for x, y in points], fill=color)
            x = 515 if flipped else 85
            p.ellipse((x - 65, 216 + offset, x + 65, 346 + offset), fill=color)
    p.rounded_rectangle((84, 69, 516, 248), 90, fill="#393762")
    for x, y, color in [(427, 118, MINT), (469, 159, GOLD), (385, 159, PINK), (427, 200, PURPLE)]:
        p.ellipse((x - 16, y - 16, x + 16, y + 16), fill=color)
    for rect in ((115, 141, 229, 177), (154, 102, 190, 216)):
        p.rounded_rectangle(rect, 9, fill=WHITE)
    for x in (267, 309):
        p.rounded_rectangle((x, 151, x + 24, 164), 6, fill="#9891de")
    pad = pad.rotate(12, Image.Resampling.BICUBIC, expand=True)
    art.alpha_composite(pad, ((780 - pad.width) // 2, (490 - pad.height) // 2))
    for x, y, size, color in [(80, 148, 32, MINT), (720, 345, 29, GOLD), (166, 69, 16, PURPLE)]:
        draw.polygon(
            [
                (x - size, y),
                (x - 7, y - 7),
                (x, y - size),
                (x + 7, y - 7),
                (x + size, y),
                (x + 7, y + 7),
                (x, y + size),
                (x - 7, y + 7),
            ],
            fill=color,
        )
    art = art.resize((316, 199), Image.Resampling.LANCZOS)
    image.paste(art, (725, 72), art)
    return image


class Canvas:
    def __init__(self, height):
        self.image = Image.new("RGB", (WIDTH, height), BG)
        self.image.paste(banner())
        self.draw = ImageDraw.Draw(self.image)

    def label(self, x, y, text, size, color=WHITE, *, right=False, bold=True, width=None):
        face = font(size, bold)
        if width and face.getlength(text) > width:
            # Monetary amounts must always fit in full.
            if text.endswith(" €"):
                face = font(int(size * width / face.getlength(text)), bold)
            else:
                text = text.rstrip()
                while text and face.getlength(text + "…") > width:
                    text = text[:-1]
                text += "…"
        self.draw.text((x, y), text, font=face, fill=color, anchor="rm" if right else "lm")

    def divider(self, y):
        self.draw.line((PAD, y, RIGHT, y), fill=LINE, width=2)

    def header(self, r):
        for i, color in enumerate(COLORS[:3]):
            x = PAD + 15 * i
            self.draw.rounded_rectangle((x, 51 - 8 * i, x + 9, 66), radius=4, fill=color)
        title = next(iter(r.names.values())) if r.single else "Alle Personen"
        self.label(PAD + 62, 50, title, 36, width=483)
        dates = (
            f"{r.start:%d.%m.%Y} – {r.end:%d.%m.%Y}" if r.start != r.end else f"{r.start:%d.%m.%Y}"
        )
        self.label(RIGHT, 50, dates, 30, MUTED, right=True)
        self.label(PAD - 4, 150, money(r.total), 90, width=655)
        items = []
        if not r.single:
            items.append("1 Person" if len(r.users) == 1 else f"{len(r.users)} Personen")
        items.append("1 Spiel" if len(r.games) == 1 else f"{len(r.games)} Spiele")
        items.append("1 Eintrag" if len(r.entries) == 1 else f"{len(r.entries)} Einträge")
        self.label(PAD, 229, "   ·   ".join(items), 32, MUTED, bold=False, width=670)
        self.divider(285)

    def heading(self, title, caption, y=344):
        self.label(PAD, y, title, 40)
        self.label(RIGHT, y, caption, 29, MUTED, right=True, bold=False, width=440)

    def track(self, x, y, width, height, parts, scale, vertical=False):
        """Draw proportional segments at cumulative positions, with rounded ends."""
        length = height if vertical else width
        pos = total = 0
        for color, value in parts:
            total += value
            end = round(length * total / scale)
            if end > pos:
                if vertical:
                    rect = (x, y + height - end, x + width, y + height - pos - 1)
                else:
                    rect = (x + pos, y, x + end - 1, y + height)
                self.draw.rounded_rectangle(rect, min(8, (end - pos) // 2), fill=color)
                pos = end

    def png(self):
        buffer = BytesIO()
        self.image.save(buffer, "PNG")
        buffer.seek(0)
        return buffer


def _overview(r, page, caption):
    rows = (r.games if r.single else r.users).most_common()
    selected = rows[page * RANKS : (page + 1) * RANKS]
    palette = dict(zip((g for g, _ in r.games.most_common()), COLORS[:5]))
    legend = list(palette.items())
    if len(r.games) > len(palette):
        legend.append(("Weitere Spiele", OTHER))

    def parts(amounts):
        known = [(color, amounts[g]) for g, color in palette.items()]
        rest = amounts.total() - sum(value for _, value in known)
        return known + [(OTHER, rest)]

    show_legend = not r.single or len(r.games) > RANKS
    legend_y = 400 + len(selected) * 92
    axis = legend_y + (ceil(len(legend) / 2) * 53 + 28 if show_legend else 0)
    canvas = Canvas(axis + 390)
    canvas.header(r)
    canvas.heading("Nach Spiel" if r.single else "Nach Person", caption or "Summe")
    for i, (item, value) in enumerate(selected):
        y = 418 + i * 92
        label = item if r.single else r.names[item]
        segments = [(palette.get(item, OTHER), value)] if r.single else parts(r.by_user[item])
        canvas.label(PAD, y, label, 36, width=605)
        canvas.label(RIGHT, y, money(value), 36, right=True, width=330)
        canvas.draw.rounded_rectangle((PAD, y + 31, RIGHT, y + 55), 8, fill=TRACK)
        canvas.track(PAD, y + 31, RIGHT - PAD, 24, segments, rows[0][1])
    if show_legend:
        for i, (game, color) in enumerate(legend):
            x = PAD + i % 2 * 494
            y = legend_y + i // 2 * 53 + 22
            canvas.draw.rounded_rectangle((x, y - 11, x + 22, y + 11), 7, fill=color)
            canvas.label(x + 40, y, game, 32, width=425, bold=False)
    canvas.divider(axis)
    unit, labels, buckets = timeline(r)
    canvas.heading("Verlauf", "je " + unit, y=axis + 59)
    highest = max(bucket.total() for bucket in buckets)
    space = (RIGHT - PAD) / len(labels)
    for i, (label, bucket) in enumerate(zip(labels, buckets)):
        x = round(PAD + (i + 0.5) * space)
        w = min(112, int(space * 0.60))
        bottom = axis + 293
        y = bottom - round(147 * bucket.total() / highest)
        if bucket:
            canvas.track(x - w // 2, bottom - 147, w, 147, parts(bucket), highest, vertical=True)
        else:
            canvas.draw.rounded_rectangle(
                (x - w // 2, bottom - 5, x + w // 2, bottom), 3, fill=TRACK
            )
        text = money(bucket.total()) if bucket else "–"
        face = font(min(30, int((space - 6) * 30 / font(30, True).getlength(text))), True)
        canvas.draw.text((x, y - 32), text, anchor="mm", font=face, fill=WHITE if bucket else MUTED)
        canvas.draw.text((x, bottom + 45), label, anchor="mm", font=font(29, False), fill=MUTED)
    return canvas


def _matrix(r, page, caption):
    users, games = _matrix_slice(r, page)
    canvas = Canvas(615 + 90 * len(games))
    canvas.header(r)
    canvas.heading("Spiele × Personen", caption)
    cell = (RIGHT - 410) // len(users)
    maximum = max(max(row.values()) for row in r.by_user.values())
    canvas.label(PAD, 438, "Spiel", 31, MUTED)
    for i, (user_id, _) in enumerate(users):
        canvas.label(
            410 + (i + 1) * cell - 12, 438, r.names[user_id], 31, MINT, right=True, width=cell - 20
        )
    for j, (game, _) in enumerate(games):
        y = 515 + j * 90
        canvas.label(PAD, y, game, 32, width=330, bold=False)
        for i, (user_id, _) in enumerate(users):
            x = 410 + i * cell
            value = r.by_user[user_id][game]
            canvas.draw.rounded_rectangle((x, y - 35, x + cell - 8, y + 35), 12, fill=TRACK)
            if value:
                intensity = int(73 * (value / maximum) ** 0.6)
                canvas.draw.rounded_rectangle(
                    (x, y - 35, x + cell - 8, y + 35),
                    12,
                    fill=(32, 61 + intensity, 76 + intensity // 2),
                )
            canvas.label(
                x + cell - 20,
                y,
                money(value) if value else "–",
                31,
                WHITE if value else MUTED,
                width=cell - 36,
                right=True,
            )
    y = 515 + len(games) * 90
    canvas.divider(y - 34)
    canvas.label(PAD, y + 18, "Alle Spiele", 32)
    for i, (_, amount) in enumerate(users):
        canvas.label(
            410 + (i + 1) * cell - 20, y + 18, money(amount), 32, MINT, width=cell - 28, right=True
        )
    return canvas


def _entries(r, page, caption):
    rows = r.entries[page * ENTRIES : (page + 1) * ENTRIES]
    canvas = Canvas(420 + 113 * len(rows))
    canvas.header(r)
    canvas.heading("Einträge", caption)
    for i, item in enumerate(rows):
        y = 421 + i * 113
        canvas.label(PAD, y, item.game, 35, width=628)
        label = f"{item.day:%d.%m.%Y}"
        if not r.single:
            label += "  ·  " + r.names[item.user_id]
        canvas.label(PAD, y + 44, label, 30, MUTED, bold=False, width=635)
        canvas.label(RIGHT, y + 18, money(item.cents), 36, MINT, right=True, width=318)
        if i + 1 < len(rows):
            canvas.divider(y + 78)
    return canvas


def render(report: Report, mode="overview", page=0) -> BytesIO:
    count = pages(report, mode)
    if not 0 <= page < count:
        raise ValueError("Invalid page")
    caption = f"Seite {page + 1} / {count}" if count > 1 else ""
    renderer = {"overview": _overview, "matrix": _matrix, "entries": _entries}[mode]
    return renderer(report, page, caption).png()
