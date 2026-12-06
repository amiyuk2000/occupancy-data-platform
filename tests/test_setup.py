"""Checks that the toolchain is installed and importable."""

import dagster
import dagster_dbt
import duckdb
import pyarrow

import occupancy_platform


def test_package_imports():
    assert occupancy_platform.__version__ == "0.1.0"


def test_duckdb_handles_toronto_time_zone():
    # 00:30 UTC on a Thursday is 20:30 on Wednesday in Toronto (EDT, UTC-4).
    con = duckdb.connect()
    local = con.execute(
        "select cast(timezone('America/Toronto', timestamptz '2026-10-08 00:30:00+00') as date)"
    ).fetchone()[0]
    assert str(local) == "2026-10-07"


def test_libraries_present():
    assert dagster.__version__
    assert dagster_dbt.__version__
    assert pyarrow.__version__
