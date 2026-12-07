"""Bronze ingestion. Expected values are written as literals, not computed by the code under test."""

import hashlib
import hmac
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest

from occupancy_platform.generate import generate, write
from occupancy_platform.ingest import ingest, pseudonymise

NOW = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)  # a Monday morning, after the last week closed
KEY = "test-key"


@pytest.fixture
def paths(tmp_path):
    return tmp_path / "landing", tmp_path / "bronze", tmp_path / "warehouse.duckdb"


@pytest.fixture(scope="module")
def sample():
    return generate()


def run(paths, now=NOW, key=KEY):
    landing, bronze, warehouse = paths
    return ingest(landing, bronze, warehouse, now, key)


def bronze_rows(bronze: Path, source: str):
    files = sorted((bronze / source).rglob("*.parquet"))
    return [row for f in files for row in pq.read_table(f).to_pylist()]


def load_log(warehouse: Path):
    with duckdb.connect(str(warehouse), read_only=True) as con:
        return con.execute(
            "select source, file_name, status, row_count, reason"
            " from bronze.load_log order by source, file_name"
        ).fetchall()


def test_loads_every_landing_file(paths, sample):
    write(sample, paths[0])
    results = run(paths)
    assert [r.status for r in results].count("loaded") == 26
    assert sum(r.rows for r in results if r.source == "badges") == 15_733
    assert sum(r.rows for r in results if r.source == "headcount") == 48
    assert sum(r.rows for r in results if r.source == "readers") == 7
    assert sum(r.rows for r in results if r.source == "closures") == 0


def test_running_twice_loads_nothing_new(paths, sample):
    write(sample, paths[0])
    run(paths)
    again = run(paths)
    assert {r.status for r in again} == {"skipped"}
    assert len(load_log(paths[2])) == 26


def test_weeks_arriving_one_at_a_time(paths, sample):
    write(sample, paths[0], week=date(2026, 8, 24))
    first = run(paths)
    assert sorted(f"{r.source}/{r.file_name}" for r in first if r.status == "loaded") == [
        "badges/badges_2026-08-24.csv",
        "closures/closures.csv",
        "headcount/headcount_2026-08-24.csv",
        "readers/reader_map.csv",
    ]
    write(sample, paths[0], week=date(2026, 8, 31))
    second = run(paths)
    # The reference files are unchanged, so only the new week's two files load.
    assert sorted(r.file_name for r in second if r.status == "loaded") == [
        "badges_2026-08-31.csv",
        "headcount_2026-08-31.csv",
    ]


def test_bronze_is_partitioned_by_week(paths, sample):
    write(sample, paths[0])
    run(paths)
    weeks = sorted(p.name for p in (paths[1] / "badges").iterdir())
    assert weeks[0] == "week=2026-08-24"
    assert weeks[-1] == "week=2026-11-09"
    assert len(weeks) == 12


def test_badge_ids_never_reach_disk(paths, sample):
    write(sample, paths[0])
    run(paths)
    for parquet in paths[1].rglob("*.parquet"):
        data = parquet.read_bytes()
        for raw in (b"BAY-0001", b"MIS-0011", b"KW-0003", b"V-BAY-", b"C-BAY-1"):
            assert raw not in data, f"{raw!r} found in {parquet.name}"


def test_pseudonym_is_a_keyed_hash():
    expected = hmac.new(b"test-key", b"BAY-0001", hashlib.sha256).hexdigest()
    assert pseudonymise("BAY-0001", "test-key") == expected
    assert pseudonymise("BAY-0001", "another-key") != expected
    assert len(expected) == 64


def test_every_row_carries_its_lineage(paths, sample):
    write(sample, paths[0], week=date(2026, 8, 24))
    run(paths)
    rows = bronze_rows(paths[1], "badges")
    file_bytes = (paths[0] / "badges" / "badges_2026-08-24.csv").read_bytes()
    assert {r["_file_name"] for r in rows} == {"badges_2026-08-24.csv"}
    assert {r["_file_hash"] for r in rows} == {hashlib.sha256(file_bytes).hexdigest()}
    assert [r["_line_number"] for r in rows[:3]] == [2, 3, 4]  # line 1 is the header
    assert {r["_loaded_at"] for r in rows} == {NOW}


def test_values_are_kept_as_text_exactly_as_received(paths, sample):
    write(sample, paths[0], week=date(2026, 9, 7))
    run(paths)
    rows = bronze_rows(paths[1], "badges")
    impossible = [r for r in rows if r["timestamp"] == "2026-09-32T13:00:00Z"]
    assert len(impossible) == 1 and impossible[0]["reader_id"] == "BAY-MAIN"
    assert sum(r["reader_id"] == "LOBBY-X" for r in rows) == 2
    assert sum(r["card_type"] == "" for r in rows) == 1
    assert sum(r["card_type"] == "guest" for r in rows) == 1


def test_wrong_header_rejects_the_whole_file(paths):
    folder = paths[0] / "badges"
    folder.mkdir(parents=True)
    (folder / "badges_2026-08-24.csv").write_text(
        "badge,reader,time\nBAY-0001,BAY-MAIN,2026-08-24T12:00:00Z\n"
    )
    results = run(paths)
    assert [(r.status, r.reason) for r in results] == [
        ("rejected", "header is badge, reader, time; expected badge_id, reader_id, timestamp, card_type")
    ]
    assert not (paths[1] / "badges").exists()
    assert load_log(paths[2])[0][2] == "rejected"


def test_weekly_file_without_a_date_in_its_name_is_rejected(paths):
    folder = paths[0] / "badges"
    folder.mkdir(parents=True)
    (folder / "badges_latest.csv").write_text("badge_id,reader_id,timestamp,card_type\n")
    assert run(paths)[0].reason == "file name has no week date, such as _2026-08-24.csv"


def test_rows_with_the_wrong_number_of_fields_are_kept_with_their_count(paths):
    folder = paths[0] / "badges"
    folder.mkdir(parents=True)
    (folder / "badges_2026-08-24.csv").write_text(
        "badge_id,reader_id,timestamp,card_type\n"
        "BAY-0001,BAY-MAIN,2026-08-24T12:00:00Z,employee\n"
        "BAY-0002,BAY-MAIN\n"
        "BAY-0003,BAY-MAIN,2026-08-24T12:00:00Z,employee,extra\n"
    )
    run(paths)
    rows = bronze_rows(paths[1], "badges")
    assert [r["_field_count"] for r in rows] == [4, 2, 5]
    assert rows[1]["timestamp"] == "" and rows[1]["card_type"] == ""
    assert rows[2]["card_type"] == "employee"


def test_a_corrected_week_is_kept_beside_the_original(paths):
    folder = paths[0] / "badges"
    folder.mkdir(parents=True)
    header = "badge_id,reader_id,timestamp,card_type\n"
    (folder / "badges_2026-08-24.csv").write_text(
        header + "BAY-0001,BAY-MAIN,2026-08-24T12:00:00Z,employee\n"
    )
    run(paths)
    (folder / "badges_2026-08-24_v2.csv").write_text(
        header + "BAY-0001,BAY-P1,2026-08-24T12:00:00Z,employee\n"
    )
    later = datetime(2026, 11, 17, 7, 0, tzinfo=UTC)
    assert [r.status for r in run(paths, now=later)] == ["skipped", "loaded"]
    files = sorted(p.name for p in (paths[1] / "badges" / "week=2026-08-24").iterdir())
    assert len(files) == 2
    assert files[0].startswith("badges_2026-08-24__") and files[1].startswith("badges_2026-08-24_v2__")


def test_load_time_must_be_timezone_aware(paths):
    with pytest.raises(ValueError, match="timezone-aware"):
        run(paths, now=datetime(2026, 11, 16, 7, 0))
