"""Ontario public holidays, checked against a calendar (expected dates written by hand)."""

from datetime import date

from occupancy_platform.holidays import easter_sunday, ontario_holidays_between, ontario_public_holidays


def test_2026_holidays():
    assert [(h.date, h.name) for h in ontario_public_holidays(2026)] == [
        (date(2026, 1, 1), "New Year's Day"),
        (date(2026, 2, 16), "Family Day"),
        (date(2026, 4, 3), "Good Friday"),
        (date(2026, 5, 18), "Victoria Day"),
        (date(2026, 7, 1), "Canada Day"),
        (date(2026, 9, 7), "Labour Day"),
        (date(2026, 10, 12), "Thanksgiving Day"),
        (date(2026, 12, 25), "Christmas Day"),
        (date(2026, 12, 26), "Boxing Day"),
    ]


def test_victoria_day_when_may_24_is_a_monday():
    # In 2027, May 24 is itself a Monday.
    assert ontario_public_holidays(2027)[3].date == date(2027, 5, 24)


def test_easter():
    assert easter_sunday(2024) == date(2024, 3, 31)
    assert easter_sunday(2025) == date(2025, 4, 20)
    assert easter_sunday(2026) == date(2026, 4, 5)
    assert easter_sunday(2038) == date(2038, 4, 25)  # the latest possible date


def test_holidays_in_the_sample_window():
    found = ontario_holidays_between(date(2026, 8, 24), date(2026, 11, 13))
    assert [h.name for h in found] == ["Labour Day", "Thanksgiving Day"]


def test_range_across_new_year():
    found = ontario_holidays_between(date(2026, 12, 20), date(2027, 1, 5))
    assert [h.date for h in found] == [date(2026, 12, 25), date(2026, 12, 26), date(2027, 1, 1)]
