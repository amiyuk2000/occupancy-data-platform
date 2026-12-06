# Architecture

> All data in this project is invented.

## High-level architecture

![High-level architecture: badge, reader, closure and headcount files land in local storage; Python ingests them to bronze Parquet; dbt on DuckDB cleans them to silver, quarantining broken rows, then models gold tables and the attendance mart; Dagster orchestrates every step; the results serve the Lease Consolidation Engine, dbt docs and the Dagster UI.](diagrams/architecture.svg)

This is the design the project is being built to, one step at a time (see the status list in the [README](../README.md)).

| Component | Tool | What it does |
|---|---|---|
| Sources | CSV files | Badge swipes from the access control system, the reader map, office closures and weekly HR headcount. Ontario public holidays are computed by rule. |
| Ingest | Python | Pseudonymises badge ids as each file is read, fingerprints the file so it is loaded once, and adds the file hash and line number to every row. |
| Storage | Parquet, DuckDB | Five zones: landing (files as received), bronze (raw rows), quarantine (broken rows with a reason), silver (clean events), gold (star schema and mart). |
| Clean & standardise | dbt on DuckDB | Parses timestamps, converts each swipe to its local date in Toronto, removes repeat swipes, and keeps employees at entrance readers. |
| Model & test | dbt on DuckDB | Builds the star schema, finds normal weeks, takes the median busiest and quietest day, and applies the quality gates. |
| Orchestrate | Dagster | Runs every step on a weekly schedule or when a file lands, with weekly partitions for backfills and asset checks for the gates. |
| CI | GitHub Actions | On every push: lint, unit tests, and every dbt model and test on the sample data. |
| Serving | | Peak % and quietest-day % per site for the [Lease Consolidation Engine](https://github.com/amiyuk2000/lease-consolidation-engine), passed by export rather than a live connection; dbt docs on GitHub Pages; the Dagster UI. |

## Updating the diagram

The diagram is generated from [`diagrams/architecture.py`](diagrams/architecture.py). Edit the script, regenerate, and commit both files in the same change:

```
uv run python docs/diagrams/architecture.py
```

Names in the diagram match the names in the code. Logo sources are in [`diagrams/icons/SOURCES.md`](diagrams/icons/SOURCES.md).
