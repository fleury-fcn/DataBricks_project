"""Day-ahead demand forecast: features, reference forecasts and metrics."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

N_ZONES = 50
LAG_DAYS = (1, 7, 14, 21, 28)
FEATURES = [
    "zone_rank",
    "hour",
    "iso_weekday",
    "month",
    *[f"trips_{d}d_before" for d in LAG_DAYS],
    "mean_4_weeks",
]
TARGET = "trips"


def busiest_zones_sql(demand: str, before: str) -> str:
    """Zones ranked by demand, using only days before the test period: the choice must not see the future."""
    return f"""
SELECT * FROM (
  SELECT pickup_zone_id, CAST(row_number() OVER (ORDER BY sum(trips) DESC, pickup_zone_id) - 1 AS INT) AS zone_rank
  FROM {demand} WHERE pickup_date < DATE'{before}'
  GROUP BY pickup_zone_id
) AS ranked WHERE zone_rank < {N_ZONES}"""


def features_sql(demand: str, zones: str) -> str:
    """One row per zone, day and hour, with the demand of the same hour on earlier days.

    Hours without any trip are absent from the demand table, so they are added back with zero. Every
    feature is known the day before. The day after the last one loaded is included with a null target:
    it is the day to forecast. A row whose past is not loaded is dropped.
    """
    joins = "\n".join(
        f"JOIN grid AS b{d} ON b{d}.pickup_zone_id = g.pickup_zone_id AND b{d}.hour = g.hour "
        f"AND b{d}.day = date_sub(g.day, {d})"
        for d in LAG_DAYS
    )
    lags = ", ".join(f"b{d}.trips AS trips_{d}d_before" for d in LAG_DAYS)
    return f"""
WITH loaded AS (SELECT DISTINCT pickup_date AS day FROM {demand}),
hours AS (SELECT explode(sequence(0, 23)) AS hour),
grid AS (
  SELECT z.pickup_zone_id, z.zone_rank, l.day, h.hour, coalesce(d.trips, 0) AS trips
  FROM {zones} AS z CROSS JOIN loaded AS l CROSS JOIN hours AS h
  LEFT JOIN {demand} AS d
    ON d.pickup_zone_id = z.pickup_zone_id AND d.pickup_date = l.day AND d.pickup_hour = h.hour
),
wanted AS (
  SELECT * FROM grid
  UNION ALL
  SELECT z.pickup_zone_id, z.zone_rank, n.day, h.hour, NULL
  FROM {zones} AS z CROSS JOIN (SELECT date_add(max(day), 1) AS day FROM loaded) AS n CROSS JOIN hours AS h
)
SELECT g.pickup_zone_id, g.day, g.hour, g.trips,
       g.zone_rank, weekday(g.day) + 1 AS iso_weekday, month(g.day) AS month,
       {lags},
       (b7.trips + b14.trips + b21.trips + b28.trips) / 4 AS mean_4_weeks
FROM wanted AS g
{joins}"""


def test_period(last_day: date, start: str = "auto", end: str = "auto") -> tuple[str, str]:
    """Days used to judge the model. `auto` takes the month of the last day loaded and the one before it."""
    if start == "auto":
        previous_month = last_day.replace(day=1) - timedelta(days=1)
        start = previous_month.replace(day=1).isoformat()
    return start, last_day.isoformat() if end == "auto" else end


def scores(actual, predicted) -> dict[str, float]:
    """MAE is in trips per hour. WAPE is the total error divided by the total demand."""
    actual, predicted = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    error = np.abs(actual - predicted)
    return {"mae": float(error.mean()), "wape": float(error.sum() / actual.sum())}
