"""Generates the invented sample data and writes it to the landing folder.

INVENTED SAMPLE DATA. Made-up badge swipes, people and headcounts for four made-up
sites, built to exercise every rule in the pipeline. Not real people or buildings.

The badge swipes reproduce the sample export in the Lease Consolidation Engine
(lib/pipeline/sample-badges.ts), with the same seeded random numbers, so both projects
measure the same invented offices. This version writes one file per week.

    uv run generate-sample                      # all 12 weeks
    uv run generate-sample --week 2026-08-24    # one week, to simulate weeks arriving
"""

from __future__ import annotations

import argparse
import csv
import io
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from occupancy_platform.holidays import ontario_holidays_between

TIME_ZONE = ZoneInfo("America/Toronto")
DEFAULT_FIRST_WEEK = date(2026, 8, 24)  # the window in the Lease Consolidation Engine's worked example
DEFAULT_WEEKS = 12

BADGE_COLUMNS = ["badge_id", "reader_id", "timestamp", "card_type"]
HEADCOUNT_COLUMNS = ["site_code", "site_name", "people_assigned", "snapshot_date"]
READER_COLUMNS = ["reader_id", "site_code", "site_name", "reader_type"]
CLOSURE_COLUMNS = ["date", "description"]


@dataclass(frozen=True)
class Site:
    code: str
    name: str
    headcount: int  # people assigned at the start of the window
    entrances: tuple[str, ...]
    internal: str | None
    peak: int  # typical busiest day; weekly values vary around it
    quiet: int  # typical quietest day
    visitors_per_day: int
    contractors_per_day: int
    first_week: int = 0  # weeks before this have no data (a badge system installed recently)
    outage_week: int | None = None  # a week whose Friday has no entrance data (a failed reader)
    # Week index -> people assigned from that week on (HR changes during the window).
    headcount_changes: dict[int, int] = field(default_factory=dict)


SITES: tuple[Site, ...] = (
    Site(
        "BAY",
        "Bay Street Tower (sample)",
        260,
        ("BAY-MAIN", "BAY-P1"),
        "BAY-F12",
        143,
        52,
        6,
        2,
        outage_week=9,
    ),
    Site(
        "MIS",
        "Mississauga Campus (sample)",
        150,
        ("MIS-A", "MIS-B"),
        None,
        75,
        23,
        3,
        2,
        headcount_changes={8: 156},
    ),
    Site("OTT", "Ottawa Centre (sample)", 70, ("OTT-MAIN",), None, 42, 18, 1, 0, first_week=8),
    Site(
        "KW", "King West Studio (sample)", 45, ("KW-FRONT",), None, 32, 14, 2, 0, headcount_changes={10: 44}
    ),
)

# Weekly busiest and quietest days move around the typical value, so the median lands on it.
PEAK_SWING = (0, 3, 0, -3, 0)
QUIET_SWING = (0, -2, 0, 1, 0)
# Where the other days sit between the quietest and the busiest.
DAY_SHAPE = (0.1, 0.7, 0.95, 0.85, 0.1)


@dataclass
class Landing:
    """Everything the generator writes, by file path relative to the landing folder."""

    files: dict[str, str]


def generate(first_week: date = DEFAULT_FIRST_WEEK, weeks: int = DEFAULT_WEEKS) -> Landing:
    if first_week.weekday() != 0:
        raise ValueError(f"first_week must be a Monday, got {first_week} ({first_week:%A})")
    window_end = first_week + timedelta(days=(weeks - 1) * 7 + 4)
    closed = {h.date for h in ontario_holidays_between(first_week, window_end)}

    rows: dict[date, list[tuple[str, str]]] = {first_week + timedelta(weeks=w): [] for w in range(weeks)}

    def add(badge: str, reader: str, day: date, minutes: int, card: str) -> None:
        ts = utc_timestamp(day, minutes)
        rows[week_of(day)].append((ts, f"{badge},{reader},{ts},{card}"))

    for site in SITES:
        rand = seeded_random(f"{site.name}:{first_week.isoformat()}")
        pool = [f"{site.code}-{i + 1:04d}" for i in range(max(site.headcount, site.peak))]

        for w in range(site.first_week, weeks):
            monday = first_week + timedelta(weeks=w)
            peak = site.peak + PEAK_SWING[w % 5]
            quiet = site.quiet + QUIET_SWING[w % 5]
            peak_day = 3 if w % 5 == 1 else 2
            quiet_day = 0 if w % 2 == 0 else 4
            for d in range(5):
                day = monday + timedelta(days=d)
                if day in closed:
                    continue
                if d == peak_day:
                    count = peak
                elif d == quiet_day:
                    count = quiet
                else:
                    count = min(peak - 1, max(quiet + 1, quiet + js_round((peak - quiet) * DAY_SHAPE[d])))
                outage = site.outage_week == w and d == 4
                for i, badge in enumerate(pick(pool, count, rand)):
                    if outage:
                        continue
                    entrance = site.entrances[int(rand() * len(site.entrances))]
                    # One evening arrival a day at Bay Street: after 8 pm in Toronto is the next day in UTC.
                    arrive = (
                        20 * 60 + 15 if site.code == "BAY" and i == 0 else 7 * 60 + 30 + int(rand() * 150)
                    )
                    add(badge, entrance, day, arrive, "employee")
                    if rand() < 0.25:
                        add(badge, entrance, day, 12 * 60 + 30 + int(rand() * 90), "employee")
                    if site.internal and rand() < 0.2:
                        add(badge, site.internal, day, arrive + 5, "employee")
                for v in range(site.visitors_per_day):
                    add(f"V-{site.code}-{w}{d}{v}", site.entrances[0], day, 10 * 60 + v * 20, "visitor")
                for c in range(site.contractors_per_day):
                    add(f"C-{site.code}-{c + 1}", site.entrances[0], day, 7 * 60 + c * 10, "contractor")
        # A few people in on the first Saturday: real, but not part of a working week.
        if site.code == "BAY":
            for i, badge in enumerate(pool[:5]):
                add(badge, "BAY-MAIN", first_week + timedelta(days=5), 10 * 60 + i * 7, "employee")

    # Rows a real export contains now and then, which the pipeline must quarantine, not count.
    day = first_week + timedelta(days=14)
    broken = [
        f"BAY-0007,LOBBY-X,{utc_timestamp(day, 9 * 60)},employee",  # unknown reader
        f"BAY-0008,LOBBY-X,{utc_timestamp(day, 9 * 60 + 2)},employee",  # unknown reader
        f"BAY-0009,BAY-MAIN,{day.isoformat()[:8]}32T13:00:00Z,employee",  # impossible date
        f"KW-0003,KW-FRONT,{utc_timestamp(day, 8 * 60)},",  # missing card type
        f"MIS-0011,MIS-A,{utc_timestamp(day, 8 * 60)},guest",  # unknown card type
    ]

    files: dict[str, str] = {}
    for monday, week_rows in rows.items():
        week_rows.sort(key=lambda r: r[0])
        lines = [line for _, line in week_rows]
        if monday == week_of(day):
            for i, line in enumerate(broken):
                lines.insert((i + 1) * len(lines) // (len(broken) + 1), line)
        files[f"badges/badges_{monday.isoformat()}.csv"] = "\n".join([",".join(BADGE_COLUMNS), *lines]) + "\n"
        files[f"headcount/headcount_{monday.isoformat()}.csv"] = headcount_snapshot(monday, first_week)

    files["readers/reader_map.csv"] = to_csv(
        READER_COLUMNS,
        [
            (reader, site.code, site.name, kind)
            for site in SITES
            for reader, kind in [
                *((e, "entrance") for e in site.entrances),
                *(((site.internal, "internal"),) if site.internal else ()),
            ]
        ],
    )
    files["closures/closures.csv"] = to_csv(CLOSURE_COLUMNS, [])  # none in the sample; holidays are automatic
    return Landing(files)


def headcount_snapshot(monday: date, first_week: date) -> str:
    """The HR extract taken on a Monday: people assigned to each site that week."""
    w = (monday - first_week).days // 7
    rows = []
    for site in SITES:
        assigned = site.headcount
        for from_week, value in sorted(site.headcount_changes.items()):
            if w >= from_week:
                assigned = value
        rows.append((site.code, site.name, assigned, monday.isoformat()))
    return to_csv(HEADCOUNT_COLUMNS, rows)


def write(landing: Landing, root: Path, week: date | None = None) -> list[Path]:
    """Writes the files under `root`. With `week`, only that week's files and the reference files."""
    written = []
    for relative, content in landing.files.items():
        weekly = relative.startswith(("badges/", "headcount/"))
        if week is not None and weekly and not relative.endswith(f"_{week.isoformat()}.csv"):
            continue
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        written.append(path)
    return written


# --- helpers ------------------------------------------------------------------------------
def week_of(day: date) -> date:
    """The Monday of the week containing `day`."""
    return day - timedelta(days=day.weekday())


def utc_timestamp(day: date, minutes_after_midnight: int) -> str:
    """A local wall-clock time at the site, as a UTC timestamp such as 2026-10-08T00:15:00Z."""
    local = datetime(
        day.year,
        day.month,
        day.day,
        minutes_after_midnight // 60,
        minutes_after_midnight % 60,
        tzinfo=TIME_ZONE,
    )
    return local.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_csv(columns: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue()


def js_round(x: float) -> int:
    """JavaScript's Math.round (halves round towards +infinity), to match the original generator.

    Python's round() rounds halves to even, which would give different counts.
    """
    return math.floor(x + 0.5)


def pick[T](items: Sequence[T], n: int, rand: Callable[[], float]) -> list[T]:
    """`n` distinct items, chosen with the seeded generator so the sample is the same every time."""
    copy = list(items)
    for i in range(n):
        j = i + int(rand() * (len(copy) - i))
        copy[i], copy[j] = copy[j], copy[i]
    return copy[:n]


MASK = 0xFFFFFFFF


def seeded_random(seed: str) -> Callable[[], float]:
    """A FNV-1a hash of the seed, feeding a mulberry32 generator: the same numbers as the original."""
    h = 2166136261
    for ch in seed:
        h = ((h ^ ord(ch)) * 16777619) & MASK
    a = h

    def rand() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & MASK
        t = a
        t = ((t ^ (t >> 15)) * (t | 1)) & MASK
        t ^= (t + ((t ^ (t >> 7)) * (t | 61))) & MASK
        return ((t ^ (t >> 14)) & MASK) / 4294967296

    return rand


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Write the invented sample data to the landing folder.")
    parser.add_argument("--landing", type=Path, default=Path("data/landing"), help="landing folder")
    parser.add_argument(
        "--first-week",
        type=date.fromisoformat,
        default=DEFAULT_FIRST_WEEK,
        help="Monday the window starts (default: %(default)s)",
    )
    parser.add_argument(
        "--weeks", type=int, default=DEFAULT_WEEKS, help="number of weeks (default: %(default)s)"
    )
    parser.add_argument("--week", type=date.fromisoformat, help="write only this week (a Monday)")
    args = parser.parse_args(argv)

    landing = generate(args.first_week, args.weeks)
    written = write(landing, args.landing, args.week)
    swipes = sum(
        content.count("\n") - 1
        for path, content in landing.files.items()
        if path.startswith("badges/") and (args.week is None or args.week.isoformat() in path)
    )
    print(f"Wrote {len(written)} files to {args.landing} ({swipes:,} badge rows). All data is invented.")
