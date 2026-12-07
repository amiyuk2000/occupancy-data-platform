# Occupancy data platform

> **All data in this project is invented.** The badge swipes, people, sites and headcounts are made up for demonstration. No real people, buildings or client data.

Measures each office's **peak** and **quietest-day attendance** from badge data, using a data engineering stack: Python, SQL, dbt, DuckDB and Dagster.

It rebuilds the occupancy pipeline from the [Lease Consolidation Engine](https://github.com/amiyuk2000/lease-consolidation-engine) ([live demo](https://lease-consolidation-engine.vercel.app)), where these two figures size every site in a consolidation scenario. On the same hand-checked example, both implementations must give the same answer: Bay Street Tower (sample), **55% peak, 20% quietest day**.

## Architecture

![High-level architecture of the occupancy data platform](docs/diagrams/architecture.svg)

More detail in [docs/architecture.md](docs/architecture.md).

## Status

Work in progress, built one step at a time.

- [x] Step 0: Project setup
- [x] Step 1: Source data (invented badge export, reader map, closures, headcount extracts)
- [x] Step 2: Bronze: raw ingestion to Parquet
- [ ] Step 3: Silver: cleaning in dbt
- [ ] Step 4: Gold: star schema
- [ ] Step 5: Mart and quality gates
- [ ] Step 6: Tests
- [ ] Step 7: Orchestration with Dagster
- [ ] Step 8: CI with GitHub Actions
- [ ] Step 9: Documentation

## Run it

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run generate-sample      # writes the invented sample data to data/landing/
uv run ingest               # loads new landing files into bronze Parquet
uv run pytest
```

- The source files, and the problems built into them: [docs/source-data.md](docs/source-data.md)
- The bronze layer's rules, columns and load log: [docs/bronze.md](docs/bronze.md)
