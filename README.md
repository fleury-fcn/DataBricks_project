# NYC Taxi Lakehouse

**English** · [Français](README.fr.md)

[![CI](https://github.com/fleury-fcn/DataBricks_project/actions/workflows/ci.yml/badge.svg)](https://github.com/fleury-fcn/DataBricks_project/actions/workflows/ci.yml)

A complete data platform on Databricks, from raw public files to a dashboard, a forecast and an automated
deployment. The question that drives it: **what changed for New York yellow taxis when the congestion charge
started on 5 January 2025?**

In 2025, trips touching the charging zone became faster in each of the 12 months, by 2.1 % on average, against
0.9 % for all other trips. The gain did not last: from January to October 2026, both groups were slower than one
year before. Demand rose in 2025 everywhere, but less in the zone (+14.5 %) than elsewhere (+23.7 %).

![Trips per day compared with the same month one year before](docs/images/congestion-trips.png)

These figures compare one year with the next. They do not prove that the charge is the cause.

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

Production holds 34 months, from January 2024 to October 2026: 127,837,815 source rows.

- **A tiny share of bad rows can ruin an average.** In our four-month sample, 0.03 % of the rows raised the
  average distance by 42 %. One of them claims 312,722 miles.
- **One million real trips were almost lost.** One vendor never sends the dropoff time. A rule that looked
  obvious rejected all its trips, and no indicator turned red. See [docs/quality-rules.md](docs/quality-rules.md).
- **The forecast is wrong by 14.7 %** of the demand on two months it never saw. The best simple forecast is
  wrong by 17.7 %. With only five weeks of history, the same model lost to the simple one, and was not used.

| | 2025 against 2024 | | 2026 against 2025, January to October | |
| --- | ---: | ---: | ---: | ---: |
| | In the zone | Elsewhere | In the zone | Elsewhere |
| Trips per day | +14.5 % | +23.7 % | −5.3 % | −3.8 % |
| Median speed | +2.1 % | +0.9 % | −4.1 % | −3.3 % |
| Median amount paid | +2.3 % | +1.5 % | +12.4 % | +8.7 % |

"In the zone" means that the trip starts or ends in one of the 38 official zones.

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
