"""End-to-end checks: every layer is compared with the one before it."""

from __future__ import annotations

from taxi.config import Lakehouse

# Above this share, something changed in the source and a human must look. See docs/quality-rules.md.
MAX_QUARANTINE_SHARE = 0.10
# A global share hides a vendor whose rows are all rejected, if that vendor is small. This is how one
# million real trips were first lost: see docs/quality-rules.md.
MAX_VENDOR_QUARANTINE_SHARE = 0.50
# Below this many rows in a month, a vendor's share means nothing: vendor 6 had 489 rows in January 2025.
MIN_VENDOR_ROWS = 1000


def monthly_checks(
    lake: Lakehouse,
    max_quarantine_share: float = MAX_QUARANTINE_SHARE,
    min_vendor_rows: int = MIN_VENDOR_ROWS,
) -> str:
    """One row per month and per check, with the observed and the expected value."""
    return f"""
WITH source AS (
  SELECT source_month, row_count FROM {lake.ops}.ingestion_audit
  WHERE dataset = 'trips' AND status <> 'not_published'
),
bronze AS (
  SELECT source_month, count(*) AS n, count(_rescued_data) AS rescued FROM {lake.bronze}.trips_raw GROUP BY source_month
),
silver AS (
  SELECT source_month, count(*) AS n, count(DISTINCT trip_id) AS ids, round(sum(total_amount), 2) AS revenue
  FROM {lake.silver}.trips GROUP BY source_month
),
quarantine AS (SELECT source_month, count(*) AS n FROM {lake.silver}.trips_quarantine GROUP BY source_month),
vendors AS (
  SELECT source_month, max(rejected / n) AS worst_share, max_by(vendor_id, rejected / n) AS worst_vendor
  FROM (
    SELECT source_month, vendor_id, count(*) AS n, sum(rejected) AS rejected
    FROM (
      SELECT source_month, vendor_id, 0 AS rejected FROM {lake.silver}.trips
      UNION ALL
      SELECT source_month, vendor_id, 1 AS rejected FROM {lake.silver}.trips_quarantine
    ) GROUP BY source_month, vendor_id HAVING count(*) >= {min_vendor_rows}
  ) GROUP BY source_month
),
fact AS (
  SELECT source_month, count(*) AS n, round(sum(total_amount), 2) AS revenue
  FROM {lake.gold}.fact_trips GROUP BY source_month
),
daily AS (
  SELECT date_format(pickup_date, 'yyyy-MM') AS source_month, sum(trips) AS n FROM {lake.gold}.kpi_daily GROUP BY 1
),
wide AS (
  SELECT s.source_month, s.row_count,
         coalesce(b.n, 0) AS bronze, coalesce(b.rescued, 0) AS rescued,
         coalesce(v.n, 0) AS silver, coalesce(v.ids, 0) AS ids, coalesce(v.revenue, 0) AS silver_revenue,
         coalesce(q.n, 0) AS quarantine,
         coalesce(f.n, 0) AS fact, coalesce(f.revenue, 0) AS fact_revenue, coalesce(d.n, 0) AS daily
  FROM source s
  LEFT JOIN bronze b USING (source_month) LEFT JOIN silver v USING (source_month)
  LEFT JOIN quarantine q USING (source_month) LEFT JOIN fact f USING (source_month)
  LEFT JOIN daily d USING (source_month)
)
SELECT source_month, c.*
FROM wide LATERAL VIEW inline(array(
  named_struct('check_name', 'bronze_equals_source_file', 'passed', bronze = row_count,
    'observed', bronze, 'expected', row_count, 'details', 'Rows in Bronze and in the Parquet footer'),
  named_struct('check_name', 'nothing_rescued', 'passed', rescued = 0,
    'observed', rescued, 'expected', 0L, 'details', 'Values that did not fit the declared type'),
  named_struct('check_name', 'silver_ids_are_unique', 'passed', silver = ids,
    'observed', ids, 'expected', silver, 'details', 'Distinct trip_id and rows in Silver'),
  named_struct('check_name', 'silver_plus_quarantine_within_bronze', 'passed', silver + quarantine <= bronze,
    'observed', silver + quarantine, 'expected', bronze, 'details', 'The difference is the duplicates removed'),
  named_struct('check_name', 'fact_equals_silver', 'passed', fact = silver,
    'observed', fact, 'expected', silver, 'details', 'No trip lost or multiplied by the joins'),
  named_struct('check_name', 'daily_kpi_equals_fact', 'passed', daily = fact,
    'observed', daily, 'expected', fact, 'details', 'Trips in kpi_daily and in fact_trips')
)) c AS check_name, passed, observed, expected, details
UNION ALL
SELECT source_month, 'fact_revenue_equals_silver', abs(fact_revenue - silver_revenue) < 1,
       fact_revenue, silver_revenue, 'USD, 1 dollar of rounding allowed' FROM wide
UNION ALL
SELECT source_month, 'quarantine_share_is_usual', quarantine <= {max_quarantine_share} * bronze AND bronze > 0,
       round(quarantine / nullif(bronze, 0), 4), {max_quarantine_share}, 'Share of rejected rows' FROM wide
UNION ALL
SELECT source_month, 'no_vendor_mostly_rejected', worst_share <= {MAX_VENDOR_QUARANTINE_SHARE},
       round(worst_share, 4), {MAX_VENDOR_QUARANTINE_SHARE}, 'Worst vendor: ' || worst_vendor FROM vendors"""
