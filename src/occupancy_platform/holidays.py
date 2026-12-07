"""Ontario's nine public holidays.

Names are from the Government of Ontario's guide to the Employment Standards Act.
That page gives no dates, so each year's dates are calculated from the standard rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

SOURCE_NAME = "Your guide to the Employment Standards Act: Public holidays, Government of Ontario"
SOURCE_URL = "https://www.ontario.ca/document/your-guide-employment-standards-act-0/public-holidays"


@dataclass(frozen=True)
class Holiday:
    date: date
    name: str


def ontario_public_holidays(year: int) -> list[Holiday]:
    easter = easter_sunday(year)
    return [
        Holiday(date(year, 1, 1), "New Year's Day"),
        Holiday(_nth_weekday(year, 2, 0, 3), "Family Day"),  # third Monday in February
        Holiday(easter - timedelta(days=2), "Good Friday"),
        Holiday(_monday_on_or_before(date(year, 5, 24)), "Victoria Day"),
        Holiday(date(year, 7, 1), "Canada Day"),
        Holiday(_nth_weekday(year, 9, 0, 1), "Labour Day"),  # first Monday in September
        Holiday(_nth_weekday(year, 10, 0, 2), "Thanksgiving Day"),  # second Monday in October
        Holiday(date(year, 12, 25), "Christmas Day"),
        Holiday(date(year, 12, 26), "Boxing Day"),
    ]


def ontario_holidays_between(start: date, end: date) -> list[Holiday]:
    """Holidays from `start` to `end`, both included."""
    found: list[Holiday] = []
    for year in range(start.year, end.year + 1):
        found.extend(h for h in ontario_public_holidays(year) if start <= h.date <= end)
    return found


def easter_sunday(year: int) -> date:
    """Gregorian Easter Sunday (the anonymous Gregorian algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * m_) // 451
    n = h + m_ - 7 * m + 114
    return date(year, n // 31, n % 31 + 1)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """The nth `weekday` (Monday = 0) of a month."""
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + (n - 1) * 7)


def _monday_on_or_before(day: date) -> date:
    return day - timedelta(days=day.weekday())
