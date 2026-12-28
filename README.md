# NYC Taxi Lakehouse

[![CI](https://github.com/fleury-fcn/DataBricks_project/actions/workflows/ci.yml/badge.svg)](https://github.com/fleury-fcn/DataBricks_project/actions/workflows/ci.yml)

A complete data platform on Databricks, from raw public files to a dashboard, a forecast and an automated
deployment. The question that drives it: **what changed for New York yellow taxis when the congestion charge
started on 5 January 2025?**

@@HEADLINE@@

## What it does

```mermaid
flowchart LR
    A[TLC files<br/>one per month] --> B[Landing volume]
    B --> C[Bronze<br/>as published]
    C --> D[Silver<br/>typed, checked, unique]
    C --> Q[Quarantine<br/>rejected, with reasons]
    D --> E[Gold<br/>star schema, indicators]
    E --> F[Dashboard, Genie, alert]
    E --> G[Day-ahead forecast]
```

| Layer | Main objects | What it guarantees |
| --- | --- | --- |
| Landing | `raw_files` volume, `ops.ingestion_audit` | Every file is complete and loaded once |
| Bronze | `trips_raw` | Same number of rows as the file published by the TLC |
| Silver | `trips`, `trips_quarantine`, `zones_history` | No row disappears: valid, rejected with a reason, or counted as a duplicate |
| Gold | `fact_trips`, three dimensions, `congestion_impact`, `taxi_metrics` | One definition per indicator |
| ML | `demand_forecast`, `predictions_zone_hour` | A model is used only if it beats two simple forecasts |

## What we found

@@FINDINGS@@

## What is inside

| Subject | Where |
| --- | --- |
| Incremental ingestion, schema evolution | `src/taxi/bronze.py`, `pipelines/bronze.py` |
| Quality rules and their reasons | `src/taxi/quality.py`, [docs/quality-rules.md](docs/quality-rules.md) |
| Declarative pipeline, AUTO CDC, expectations | `pipelines/` |
| The same layers written by hand, for comparison | `notebooks/05_bronze.py` to `08_gold.py` |
| Jobs, triggers, dashboard, alert, Genie, warehouse | `resources/` |
| Unit tests and end-to-end checks | `tests/`, `src/taxi/checks.py` |
| CI and deployment | `.github/workflows/`, [docs/deployment.md](docs/deployment.md) |
| Rights, row filter, column mask | `notebooks/13_governance.py` |
| Forecast and documentation assistant | `notebooks/15_*.py` |
| Design choices and what they cost | [docs/architecture.md](docs/architecture.md) |
| What was run, what was measured, what remains | [docs/test-report.md](docs/test-report.md) |
| Sixteen lessons, in French | [lecons/](lecons/README.md) |

## Run it

You need a Databricks workspace with Unity Catalog and serverless compute, and the Databricks CLI.

```bash
git clone https://github.com/fleury-fcn/DataBricks_project && cd DataBricks_project
scripts/first_deployment.sh dev
```

Tests run on any laptop with Java 17, without Databricks:

```bash
pip install -e ".[dev]" && pytest
```

## Data

Trip records and zones: [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).
Congestion zones: [State of New York, dataset yfdc-w5jh](https://data.ny.gov/d/yfdc-w5jh). The TLC does not
guarantee the accuracy of the records. Files named `simule` contain invented corrections, used only to practise
history tracking in the lab.

## Author

Fleury Niyokwizera, Data & AI Engineer · [LinkedIn](https://www.linkedin.com/in/fleury-niyokwizera)
