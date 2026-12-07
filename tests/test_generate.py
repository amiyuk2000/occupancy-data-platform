"""The invented sample data. Expected values are written as literals, not computed by the generator."""

import csv
from collections import defaultdict
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from occupancy_platform.generate import generate, seeded_random, write

TORONTO = ZoneInfo("America/Toronto")
ENTRANCES = {"BAY-MAIN", "BAY-P1", "MIS-A", "MIS-B", "OTT-MAIN", "KW-FRONT"}


@pytest.fixture(scope="module")
def landing():
    return generate()


def badge_rows(landing):
    for path, content in landing.files.items():
        if path.startswith("badges/"):
            for row in csv.DictReader(content.splitlines()):
                yield path, row


def people_per_day(landing):
    """Unique employees at entrance readers, per site prefix and local Toronto date."""
    people = defaultdict(set)
    for _, row in badge_rows(landing):
        if row["card_type"] != "employee" or row["reader_id"] not in ENTRANCES:
            continue
        try:
            utc = datetime.strptime(row["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        except ValueError:
            continue  # a deliberately broken row
        people[(row["reader_id"].split("-")[0], utc.astimezone(TORONTO).date())].add(row["badge_id"])
    return {key: len(badges) for key, badges in people.items()}


def test_random_numbers_match_the_original_javascript():
    # First three values from the Lease Consolidation Engine's generator, run in Node.
    rand = seeded_random("Bay Street Tower (sample):2026-08-24")
    assert [rand(), rand(), rand()] == [0.8835375809576362, 0.540569934528321, 0.4075443996116519]


def test_one_badge_file_and_one_headcount_file_per_week(landing):
    badges = sorted(p for p in landing.files if p.startswith("badges/"))
    assert len(badges) == 12
    assert badges[0] == "badges/badges_2026-08-24.csv"
    assert badges[-1] == "badges/badges_2026-11-09.csv"
    assert sum(p.startswith("headcount/") for p in landing.files) == 12
    assert "readers/reader_map.csv" in landing.files
    assert "closures/closures.csv" in landing.files


def test_row_count_matches_the_lease_engine_sample(landing):
    assert sum(1 for _ in badge_rows(landing)) == 15_733


def test_same_output_every_time(landing):
    assert generate().files == landing.files


def test_busiest_and_quietest_days_are_built_in(landing):
    counts = people_per_day(landing)
    assert counts[("BAY", date(2026, 8, 26))] == 143  # week 1 busiest, a Wednesday
    assert counts[("BAY", date(2026, 8, 24))] == 52  # week 1 quietest, a Monday
    assert counts[("BAY", date(2026, 9, 3))] == 146  # week 2 busiest, a Thursday
    assert counts[("BAY", date(2026, 9, 4))] == 50  # week 2 quietest, a Friday


def test_public_holidays_have_no_employee_entries(landing):
    counts = people_per_day(landing)
    for site in ("BAY", "MIS", "KW"):
        assert (site, date(2026, 9, 7)) not in counts  # Labour Day
        assert (site, date(2026, 10, 12)) not in counts  # Thanksgiving


def test_reader_outage_leaves_a_friday_empty(landing):
    counts = people_per_day(landing)
    assert ("BAY", date(2026, 10, 30)) not in counts
    assert counts[("BAY", date(2026, 10, 29))] > 0


def test_ottawa_has_data_only_from_its_ninth_week(landing):
    days = sorted(day for site, day in people_per_day(landing) if site == "OTT")
    assert days[0] == date(2026, 10, 19)


def test_evening_arrival_crosses_midnight_in_utc(landing):
    week = landing.files["badges/badges_2026-10-05.csv"]
    assert ",2026-10-08T00:15:00Z,employee" in week  # 20:15 on Wednesday 7 October, EDT
    week = landing.files["badges/badges_2026-11-02.csv"]
    assert ",2026-11-05T01:15:00Z,employee" in week  # 20:15 on Wednesday 4 November, EST


def test_weekend_visits(landing):
    counts = people_per_day(landing)
    assert counts[("BAY", date(2026, 8, 29))] == 5  # the first Saturday


def test_visitors_contractors_and_internal_doors_are_present(landing):
    kinds = defaultdict(int)
    for _, row in badge_rows(landing):
        kinds[row["card_type"]] += 1
        kinds[row["reader_id"]] += 1
    assert kinds["visitor"] > 0
    assert kinds["contractor"] > 0
    assert kinds["BAY-F12"] > 0


def test_broken_rows_are_in_the_week_they_belong_to(landing):
    week = landing.files["badges/badges_2026-09-07.csv"].splitlines()
    assert "BAY-0009,BAY-MAIN,2026-09-32T13:00:00Z,employee" in week
    assert sum(",LOBBY-X," in line for line in week) == 2
    assert any(line.startswith("KW-0003,KW-FRONT,") and line.endswith(",") for line in week)
    assert any(line.startswith("MIS-0011,MIS-A,") and line.endswith(",guest") for line in week)


def test_headcount_changes_during_the_window(landing):
    def assigned(monday, site):
        rows = csv.DictReader(landing.files[f"headcount/headcount_{monday}.csv"].splitlines())
        return next(int(r["people_assigned"]) for r in rows if r["site_code"] == site)

    assert assigned("2026-10-12", "MIS") == 150
    assert assigned("2026-10-19", "MIS") == 156
    assert assigned("2026-10-26", "KW") == 45
    assert assigned("2026-11-02", "KW") == 44
    assert assigned("2026-11-09", "BAY") == 260


def test_first_week_must_be_a_monday():
    with pytest.raises(ValueError, match="must be a Monday"):
        generate(date(2026, 8, 25))


def test_write_one_week(tmp_path, landing):
    written = write(landing, tmp_path, week=date(2026, 9, 14))
    assert sorted(p.relative_to(tmp_path).as_posix() for p in written) == [
        "badges/badges_2026-09-14.csv",
        "closures/closures.csv",
        "headcount/headcount_2026-09-14.csv",
        "readers/reader_map.csv",
    ]
