# Bronze: raw ingestion

> All data is invented.

The ingest step loads each landing file into Parquet, exactly as received apart from pseudonymisation. Code: [`ingest.py`](../src/occupancy_platform/ingest.py).

```
uv run ingest
```

## Rules

| Rule | Why |
|---|---|
| Every column is kept as text. Nothing is parsed, cleaned or dropped. | A bad value, such as the date `2026-09-32`, reaches the cleaning step intact, so it can be quarantined with a reason instead of disappearing. |
| Badge ids are replaced with a keyed hash (HMAC-SHA-256) as each file is read. | A real badge id never reaches disk. The same person always gets the same pseudonym, so counting unique people still works. |
| Every row carries its lineage. | Any number downstream can be traced to a file and a line. |
| Each landing file becomes its own Parquet file and is never overwritten. | Bronze is the full history of what was received. A corrected week arrives as a new file; both versions are kept, and the cleaning step uses the latest. |
| A load log records every file. A file already in the log is skipped. | Running the ingest twice loads nothing new (idempotency). |
| A file with the wrong header is rejected whole, with the reason logged. | If the columns aren't what the contract says, none of its rows can be trusted. |
| A row with too few or too many fields is kept, with its real field count. | The cleaning step quarantines it with a reason. |

## Layout

```
data/bronze/
├── badges/week=2026-08-24/badges_2026-08-24__1864d9b3e96d.parquet
├── headcount/week=2026-08-24/headcount_2026-08-24__….parquet
├── readers/reader_map__….parquet
└── closures/closures__….parquet
```

Weekly sources are partitioned by the Monday in the file name. Each Parquet file is named after its landing file and the first 12 characters of its SHA-256 fingerprint. A file is written to a temporary name and then renamed, so a half-written file never appears.

## Columns

Every bronze table has the landing file's columns, as text, followed by:

| Column | Type | Meaning |
|---|---|---|
| `_field_count` | integer | How many fields the row really had. The header defines how many it should have. |
| `_file_name` | text | The landing file the row came from |
| `_file_hash` | text | SHA-256 of that file |
| `_line_number` | integer | The row's line in that file; line 1 is the header |
| `_loaded_at` | timestamp (UTC) | When the file was loaded |

## Load log

`bronze.load_log` in `data/warehouse.duckdb`:

| Column | Meaning |
|---|---|
| `source` | badges, headcount, readers or closures |
| `file_name`, `file_hash` | The landing file and its fingerprint |
| `week` | The Monday in the file name, for weekly sources |
| `row_count` | Rows loaded |
| `status`, `reason` | `loaded`, or `rejected` with the reason |
| `bronze_path` | Where the Parquet file was written |
| `loaded_at` | When |

## Pseudonymisation key

The key comes from the `PIPELINE_HASH_KEY` environment variable. Without it, the ingest uses a fixed demo key and says so. That's acceptable for invented data only. With real badge data, the key is a secret, kept out of the repository, and never changed, because changing it would make the same person look like someone new.
