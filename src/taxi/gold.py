"""Silver to Gold: one SELECT per table.

Each function returns SQL text. The notebooks (lot B) and the declarative pipeline (lot C) run the same
text on their own tables, so an indicator has one definition, tested once.
"""

from __future__ import annotations

from taxi.config import CONGESTION_PRICING_START

UNKNOWN_ZONE = 264
AIRPORT_ZONES = (1, 132, 138)  # Newark, JFK, LaGuardia

# TLC data dictionary, yellow taxis, 18 March 2025.
PAYMENT_TYPES = {
    0: "Flex Fare",
    1: "Credit card",
    2: "Cash",
    3: "No charge",
    4: "Dispute",
    5: "Unknown",
    6: "Voided trip",
}


def dim_zone(zones: str, cbd_zones: str) -> str:
    return f"""
SELECT z.zone_id, z.borough, z.zone_name, z.service_zone,
       c.zone_id IS NOT NULL AS is_congestion_zone,
       z.zone_id IN {AIRPORT_ZONES} AS is_airport
FROM {zones} AS z
LEFT JOIN {cbd_zones} AS c ON c.zone_id = z.zone_id"""


def dim_date(trips: str) -> str:
    return f"""
WITH bounds AS (
  SELECT to_date(min(source_month) || '-01') AS first_day,
         last_day(to_date(max(source_month) || '-01')) AS last_day
  FROM {trips}
)
SELECT day AS date_key,
       year(day) AS year,
       month(day) AS month,
       date_format(day, 'yyyy-MM') AS year_month,
       weekday(day) + 1 AS iso_weekday,
       date_format(day, 'EEEE') AS weekday_name,
       weekday(day) >= 5 AS is_weekend,
       day >= DATE'{CONGESTION_PRICING_START}' AS is_congestion_pricing
FROM (SELECT explode(sequence(first_day, last_day)) AS day FROM bounds)"""


def dim_payment() -> str:
    rows = ", ".join(f"({code}, '{label}')" for code, label in PAYMENT_TYPES.items())
    return f"\nSELECT payment_type_id, payment_type FROM VALUES {rows} AS t(payment_type_id, payment_type)"


def fact_trips(trips: str, zones: str) -> str:
    return f"""
SELECT t.trip_id, t.source_month,
       to_date(t.pickup_at) AS pickup_date,
       hour(t.pickup_at) AS pickup_hour,
       t.pickup_at,
       coalesce(p.zone_id, {UNKNOWN_ZONE}) AS pickup_zone_id,
       coalesce(d.zone_id, {UNKNOWN_ZONE}) AS dropoff_zone_id,
       coalesce(t.payment_type_id, 5) AS payment_type_id,
       coalesce(p.is_congestion_zone, false) OR coalesce(d.is_congestion_zone, false) AS touches_congestion_zone,
       t.passenger_count,
       t.trip_distance_mi,
       t.trip_duration_min,
       t.trip_distance_mi / (t.trip_duration_min / 60) AS average_speed_mph,
       t.fare_amount, t.tip_amount, t.tolls_amount, t.congestion_surcharge, t.airport_fee,
       coalesce(t.cbd_congestion_fee, 0) AS cbd_congestion_fee,
       t.total_amount
FROM {trips} AS t
LEFT JOIN {zones} AS p ON p.zone_id = t.pickup_zone_id
LEFT JOIN {zones} AS d ON d.zone_id = t.dropoff_zone_id"""


def kpi_daily(fact: str) -> str:
    return f"""
SELECT pickup_date,
       count(*) AS trips,
       sum(total_amount) AS revenue,
       avg(total_amount) AS average_ticket,
       avg(trip_distance_mi) AS average_distance_mi,
       avg(trip_duration_min) AS average_duration_min,
       sum(CASE WHEN payment_type_id = 1 THEN tip_amount END)
         / nullif(sum(CASE WHEN payment_type_id = 1 THEN fare_amount END), 0) AS card_tip_rate,
       avg(CASE WHEN touches_congestion_zone THEN 1D ELSE 0D END) AS congestion_zone_share
FROM {fact}
GROUP BY pickup_date"""


def demand_zone_hour(fact: str) -> str:
    return f"""
SELECT pickup_zone_id, pickup_date, pickup_hour, count(*) AS trips, sum(total_amount) AS revenue
FROM {fact}
GROUP BY pickup_zone_id, pickup_date, pickup_hour"""


def congestion_impact(fact: str) -> str:
    """Same month, one year apart, for trips that touch the zone and for all the others.

    The 1st to 4th of January are left out of every year: in 2025 the charge had not started yet, and
    removing them everywhere keeps the months comparable. The medians are exact: an approximate one
    depends on the order in which rows are read, so two correct runs would disagree.
    """
    return f"""
WITH monthly AS (
  SELECT year(pickup_date) AS year, month(pickup_date) AS month, touches_congestion_zone,
         count(*) / count(DISTINCT pickup_date) AS trips_per_day,
         median(trip_duration_min) AS median_duration_min,
         median(average_speed_mph) AS median_speed_mph,
         median(total_amount) AS median_total_amount
  FROM {fact}
  WHERE NOT (month(pickup_date) = 1 AND day(pickup_date) < {CONGESTION_PRICING_START.day})
  GROUP BY year(pickup_date), month(pickup_date), touches_congestion_zone
)
SELECT now.year, now.month, now.touches_congestion_zone,
       now.trips_per_day, before.trips_per_day AS trips_per_day_year_before,
       now.trips_per_day / before.trips_per_day - 1 AS trips_change,
       now.median_duration_min, before.median_duration_min AS median_duration_min_year_before,
       now.median_speed_mph, before.median_speed_mph AS median_speed_mph_year_before,
       now.median_speed_mph / before.median_speed_mph - 1 AS speed_change,
       now.median_total_amount, before.median_total_amount AS median_total_amount_year_before,
       now.median_total_amount / before.median_total_amount - 1 AS ticket_change
FROM monthly AS now
JOIN monthly AS before
  ON before.year = now.year - 1 AND before.month = now.month
 AND before.touches_congestion_zone = now.touches_congestion_zone"""


def quality_by_month(bronze: str, quarantine: str) -> str:
    return f"""
WITH totals AS (SELECT source_month, count(*) AS bronze_rows FROM {bronze} GROUP BY source_month),
rejected AS (
  SELECT source_month, rule, count(*) AS rejected_rows
  FROM {quarantine} LATERAL VIEW explode(failed_rules) r AS rule
  GROUP BY source_month, rule
)
SELECT r.source_month, r.rule, r.rejected_rows, t.bronze_rows, r.rejected_rows / t.bronze_rows AS rejected_share
FROM rejected AS r JOIN totals AS t ON t.source_month = r.source_month"""
