# Architecture

## Data flow

```mermaid
flowchart TD
    A[TLC website<br/>one Parquet file per month] -->|taxi-ingest, monthly| B[landing<br/>volume raw_files]
    B -->|file arrival starts taxi-lakehouse| C[bronze.trips_raw<br/>rows as published]
    C --> D{quality rules}
    D -->|valid| E[silver.trips<br/>one row per trip]
    D -->|rejected| F[silver.trips_quarantine<br/>with the reasons]
    E --> G[gold<br/>star schema and indicators]
    G --> H[metric view]
    H --> I[dashboard, Genie, alert]
    G --> J[ml<br/>day-ahead demand forecast]
```

## Decisions

Each decision has a cost. Here is what we chose, and what we gave up.

### One catalog per environment

`taxi_dev` and `taxi_prod` hold the same schemas. A query never crosses them by accident, and rights are given
once per catalog. The price is a second copy of the data, small here.

### Two versions of the medallion layers, in dev only

The `lab_*` schemas are written by hand with notebooks. The other schemas belong to the declarative pipeline.
`notebooks/09_compare_lab_and_pipeline.py` proves they are identical. Production only runs the pipeline: two
versions in production would mean two truths.

### Quality rules send rows aside, they never delete them

Every source row can be found again: in `silver.trips`, in the quarantine, or counted as a duplicate. The job
checks this balance at each run, against the row count written by the TLC in the file itself.

### AUTO CDC to remove duplicates

Exact duplicates are very rare: one row out of 13 million in our sample. AUTO CDC was still chosen, because it
also covers a file that the TLC publishes again. A stateful `dropDuplicates` would have needed to remember every
trip.

### A fingerprint as key

The source has no trip identifier. `xxhash64` over every business column gives a compact one. Within one month of
3.5 million rows, the probability of a collision is below one in a million.

### Gold as materialized views

Databricks refreshes them incrementally when it can, and recomputes them when it cannot. We describe the result
and not the update.

### Batches instead of a permanent stream

The code is streaming code, but it runs only when a file arrives. A source that publishes once a month does not
justify compute that never stops.

## Known limits

- The TLC publishes about two months late, so the forecast is a proof of method and not a live service.
- Comparing one year with the next shows a change, not its cause.
- Corrected trips slightly overstate the revenue: see [quality-rules.md](quality-rules.md).
