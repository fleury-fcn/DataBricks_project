# Databricks notebook source
# MAGIC %md
# MAGIC # Step 8 · One definition per indicator
# MAGIC A metric view stores the formula of each indicator in Unity Catalog. The dashboard, Genie and any
# MAGIC query then give the same number, whatever the grouping.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from taxi.config import Lakehouse

g = Lakehouse(dbutils.widgets.get("catalog")).gold

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE VIEW {g}.taxi_metrics
WITH METRICS LANGUAGE YAML
COMMENT 'Official definition of the taxi indicators. Query measures with MEASURE(name)'
AS $$
version: 1.1
source: {g}.fact_trips
joins:
  - name: pickup_zone
    source: {g}.dim_zone
    on: source.pickup_zone_id = pickup_zone.zone_id
  - name: calendar
    source: {g}.dim_date
    on: source.pickup_date = calendar.date_key
  - name: payment
    source: {g}.dim_payment
    on: source.payment_type_id = payment.payment_type_id
dimensions:
  - name: pickup_date
    expr: source.pickup_date
  - name: year_month
    expr: calendar.year_month
  - name: weekday_name
    expr: calendar.weekday_name
  - name: iso_weekday
    expr: calendar.iso_weekday
  - name: pickup_hour
    expr: source.pickup_hour
  - name: pickup_borough
    expr: pickup_zone.borough
  - name: pickup_zone_name
    expr: pickup_zone.zone_name
  - name: payment_type
    expr: payment.payment_type
  - name: touches_congestion_zone
    expr: source.touches_congestion_zone
measures:
  - name: trips
    expr: COUNT(1)
  - name: revenue
    expr: SUM(source.total_amount)
  - name: average_ticket
    expr: SUM(source.total_amount) / COUNT(1)
  - name: average_duration_min
    expr: AVG(source.trip_duration_min)
  - name: average_distance_mi
    expr: AVG(source.trip_distance_mi)
  - name: card_tip_rate
    expr: >-
      SUM(CASE WHEN source.payment_type_id = 1 THEN source.tip_amount END)
      / SUM(CASE WHEN source.payment_type_id = 1 THEN source.fare_amount END)
$$
""")

# COMMAND ----------

check = spark.sql(f"""
SELECT (SELECT MEASURE(trips) FROM {g}.taxi_metrics) AS from_metric_view,
       (SELECT count(*) FROM {g}.fact_trips) AS from_fact_table
""").first()
assert check.from_metric_view == check.from_fact_table, check
display(
    spark.sql(f"""
SELECT pickup_borough, MEASURE(trips) AS trips, MEASURE(average_ticket) AS average_ticket,
       MEASURE(card_tip_rate) AS card_tip_rate
FROM {g}.taxi_metrics GROUP BY pickup_borough ORDER BY trips DESC
""")
)
