# Source data

> **All data is invented.** Four made-up sites, made-up people and made-up badge swipes.

The generator writes the sample data to the landing folder, standing in for a badge system's weekly export and an HR system's weekly extract.

```
uv run generate-sample                      # all 12 weeks: 2026-08-24 to 2026-11-13
uv run generate-sample --week 2026-08-24    # one week, to simulate weeks arriving one at a time
```

## Files

| Path in `data/landing/` | Arrives | Columns |
|---|---|---|
| `badges/badges_<monday>.csv` | Weekly, one file per Monday-to-Sunday week, by local date | `badge_id, reader_id, timestamp, card_type` |
| `headcount/headcount_<monday>.csv` | Weekly, an HR snapshot taken on the Monday | `site_code, site_name, people_assigned, snapshot_date` |
| `readers/reader_map.csv` | Replaced when a reader is added, moved or removed | `reader_id, site_code, site_name, reader_type` |
| `closures/closures.csv` | Added to when an office closes (empty in the sample) | `date, description` |

- `timestamp` is UTC, in the form `2026-10-08T00:15:00Z`.
- `card_type` is `employee`, `visitor` or `contractor`.
- `reader_type` is `entrance` or `internal`. Only entrance readers count towards attendance.
- Ontario public holidays are not a file. They are calculated by rule in [`holidays.py`](../src/occupancy_platform/holidays.py), from the names on the [Government of Ontario's page](https://www.ontario.ca/document/your-guide-employment-standards-act-0/public-holidays).

Files in the landing folder are never edited after they arrive. A corrected week arrives as a new file.

## The sample

| Site | Code | People assigned | Notes |
|---|---|---|---|
| Bay Street Tower (sample) | BAY | 260 | Two entrances and an internal door; a reader outage on Friday 30 October |
| Mississauga Campus (sample) | MIS | 150, then 156 from 19 October | A headcount change during the window |
| Ottawa Centre (sample) | OTT | 70 | Badge system installed recently: data only from 19 October |
| King West Studio (sample) | KW | 45, then 44 from 2 November | A headcount change during the window |

About 15,700 badge rows over 12 weeks. They include every problem the pipeline must handle:

- repeat swipes and lunchtime re-entries
- visitors and contractors
- swipes at an internal door
- a few people in on a Saturday
- an arrival at 20:15 each day at Bay Street, which is the next day in UTC
- Labour Day and Thanksgiving, with no one in
- a Friday with no entrance data at Bay Street, from a failed reader
- five broken rows: two unknown readers, an impossible date, a missing card type and an unknown card type

## Same data as the Lease Consolidation Engine

The badge swipes are a port of the sample export in the [Lease Consolidation Engine](https://github.com/amiyuk2000/lease-consolidation-engine), with the same seeded random numbers. Run for the same window, the 12 weekly files contain exactly the same 15,733 rows as the app's single export. That was checked by running both generators and comparing every row.

Two things are new here: the export is split into weekly files, and the HR headcount snapshots change during the window, so the headcount history has something to record.
