"""Bronze: loads landing files into raw Parquet, exactly as received apart from pseudonymisation.

    uv run ingest

Rules:
- Every column is kept as text. Nothing is parsed, cleaned or dropped here; that is the
  silver layer's job, so a bad value reaches it intact and can be quarantined with a reason.
- Badge ids are pseudonymised with a keyed hash (HMAC-SHA-256) as each file is read,
  so a real badge id never reaches disk.
- Every row carries its lineage: the file name, the file's SHA-256 fingerprint, its line
  number in that file, and when it was loaded.
- Each landing file becomes its own Parquet file and is never overwritten. A corrected week
  arrives as a new file, and both versions are kept; later layers choose the latest.
- A load log in DuckDB records every file. A file whose fingerprint is already in the log
  is skipped, so running the ingest twice loads nothing new.
- A file whose header is not the expected one is rejected whole, and the log says why.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import io
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

DEMO_KEY = "occupancy-data-platform-demo"  # production sets PIPELINE_HASH_KEY to a secret


@dataclass(frozen=True)
class Source:
    name: str  # also the landing and bronze folder name
    columns: tuple[str, ...]
    pseudonymise: tuple[str, ...] = ()
    weekly: bool = False  # file names end in the Monday of their week; bronze is partitioned by it


SOURCES: tuple[Source, ...] = (
    Source(
        "badges", ("badge_id", "reader_id", "timestamp", "card_type"), pseudonymise=("badge_id",), weekly=True
    ),
    Source("headcount", ("site_code", "site_name", "people_assigned", "snapshot_date"), weekly=True),
    Source("readers", ("reader_id", "site_code", "site_name", "reader_type")),
    Source("closures", ("date", "description")),
)

LINEAGE = ("_field_count", "_file_name", "_file_hash", "_line_number", "_loaded_at")
WEEK_IN_NAME = re.compile(r"_(\d{4}-\d{2}-\d{2})(?:_[^.]*)?\.csv$")

LOAD_LOG_DDL = """
create schema if not exists bronze;
create table if not exists bronze.load_log (
    source       varchar not null,
    file_name    varchar not null,
    file_hash    varchar not null,
    week         date,
    row_count    integer,
    status       varchar not null,  -- loaded or rejected
    reason       varchar,
    bronze_path  varchar,
    loaded_at    timestamptz not null
);
"""


@dataclass(frozen=True)
class FileResult:
    source: str
    file_name: str
    status: str  # loaded, rejected or skipped
    rows: int = 0
    reason: str | None = None


def ingest(landing: Path, bronze: Path, warehouse: Path, now: datetime, key: str) -> list[FileResult]:
    """Loads every new landing file into bronze. `now` is the load time recorded on each row."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    results: list[FileResult] = []
    with duckdb.connect(str(warehouse)) as con:
        con.execute(LOAD_LOG_DDL)
        seen = {row[0] for row in con.execute("select file_hash from bronze.load_log").fetchall()}
        for source in SOURCES:
            for path in sorted((landing / source.name).glob("*.csv")):
                content = path.read_bytes()
                file_hash = hashlib.sha256(content).hexdigest()
                if file_hash in seen:
                    results.append(FileResult(source.name, path.name, "skipped", reason="already loaded"))
                    continue
                result, week, bronze_path = load_file(source, path.name, content, file_hash, bronze, now, key)
                con.execute(
                    "insert into bronze.load_log values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        source.name,
                        path.name,
                        file_hash,
                        week,
                        result.rows,
                        result.status,
                        result.reason,
                        bronze_path,
                        now,
                    ],
                )
                seen.add(file_hash)
                results.append(result)
    return results


def load_file(
    source: Source, file_name: str, content: bytes, file_hash: str, bronze: Path, now: datetime, key: str
) -> tuple[FileResult, str | None, str | None]:
    week = None
    if source.weekly:
        match = WEEK_IN_NAME.search(file_name)
        if not match:
            return (
                _rejected(source, file_name, "file name has no week date, such as _2026-08-24.csv"),
                None,
                None,
            )
        week = match.group(1)

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return _rejected(source, file_name, "file is not UTF-8 text"), week, None
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows or tuple(rows[0]) != source.columns:
        found = ", ".join(rows[0]) if rows else "an empty file"
        expected = ", ".join(source.columns)
        return _rejected(source, file_name, f"header is {found}; expected {expected}"), week, None

    width = len(source.columns)
    columns: dict[str, list] = {name: [] for name in (*source.columns, *LINEAGE)}
    for line_number, fields in enumerate(rows[1:], start=2):
        if not fields:
            continue  # a blank line is not a row
        # A row with too few or too many fields is kept, padded or cut to the header,
        # with its real field count, so silver can quarantine it with a reason.
        padded = (fields + [""] * width)[:width]
        for name, value in zip(source.columns, padded, strict=True):
            if name in source.pseudonymise and value:
                value = pseudonymise(value, key)
            columns[name].append(value)
        columns["_field_count"].append(len(fields))
        columns["_file_name"].append(file_name)
        columns["_file_hash"].append(file_hash)
        columns["_line_number"].append(line_number)
        columns["_loaded_at"].append(now)

    schema = pa.schema(
        [pa.field(name, pa.string()) for name in source.columns]
        + [
            pa.field("_field_count", pa.int32()),
            pa.field("_file_name", pa.string()),
            pa.field("_file_hash", pa.string()),
            pa.field("_line_number", pa.int32()),
            pa.field("_loaded_at", pa.timestamp("us", tz="UTC")),
        ]
    )
    table = pa.table(columns, schema=schema)

    folder = bronze / source.name / (f"week={week}" if week else "")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{Path(file_name).stem}__{file_hash[:12]}.parquet"
    temporary = target.with_suffix(".parquet.tmp")
    pq.write_table(table, temporary)
    temporary.replace(target)  # appears whole or not at all
    return FileResult(source.name, file_name, "loaded", rows=table.num_rows), week, target.as_posix()


def pseudonymise(value: str, key: str) -> str:
    """A keyed hash of an identifier: the same id always gives the same value, which can't be reversed."""
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()


def _rejected(source: Source, file_name: str, reason: str) -> FileResult:
    return FileResult(source.name, file_name, "rejected", reason=reason)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Load new landing files into bronze Parquet.")
    parser.add_argument("--landing", type=Path, default=Path("data/landing"))
    parser.add_argument("--bronze", type=Path, default=Path("data/bronze"))
    parser.add_argument("--warehouse", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args(argv)

    key = os.environ.get("PIPELINE_HASH_KEY")
    if not key:
        print("PIPELINE_HASH_KEY is not set; using the demo key. Set a secret key for real data.")
        key = DEMO_KEY
    results = ingest(args.landing, args.bronze, args.warehouse, datetime.now(UTC), key)

    for status in ("loaded", "skipped", "rejected"):
        group = [r for r in results if r.status == status]
        if group:
            rows = sum(r.rows for r in group)
            print(f"{status}: {len(group)} files" + (f", {rows:,} rows" if status == "loaded" else ""))
    for r in results:
        if r.status == "rejected":
            print(f"  rejected {r.source}/{r.file_name}: {r.reason}")
