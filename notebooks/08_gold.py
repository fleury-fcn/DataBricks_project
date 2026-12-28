# Databricks notebook source
# MAGIC %md
# MAGIC # Step 8 · Gold, written by hand
# MAGIC Builds the star schema and the indicators. The definitions are in `src/taxi/gold.py`, shared with the
# MAGIC pipeline.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from taxi import gold
from taxi.config import Lakehouse
from taxi.zones import clean_zones

lake = Lakehouse(dbutils.widgets.get("catalog"), lab=True)
silver, g = lake.silver, lake.gold

# COMMAND ----------

clean_zones(spark.table(f"{lake.bronze}.zones_raw")).createOrReplaceTempView("zones")
spark.read.csv(lake.congestion_zones_file, header=True, schema="zone_id INT").createOrReplaceTempView(
    "congestion_zones"
)

TABLES = {
    "dim_zone": (gold.dim_zone("zones", "congestion_zones"), "zone_id"),
    "dim_date": (gold.dim_date(f"{silver}.trips"), "date_key"),
    "dim_payment": (gold.dim_payment(), "payment_type_id"),
    "fact_trips": (gold.fact_trips(f"{silver}.trips", f"{g}.dim_zone"), "pickup_date, pickup_zone_id"),
    "kpi_daily": (gold.kpi_daily(f"{g}.fact_trips"), "pickup_date"),
    "demand_zone_hour": (gold.demand_zone_hour(f"{g}.fact_trips"), "pickup_date, pickup_zone_id"),
    "congestion_impact": (gold.congestion_impact(f"{g}.fact_trips"), "year"),
    "quality_by_month": (gold.quality_by_month(f"{lake.bronze}.trips_raw", f"{silver}.trips_quarantine"), "rule"),
}
for name, (query, cluster_by) in TABLES.items():
    spark.sql(f"CREATE OR REPLACE TABLE {g}.{name} CLUSTER BY ({cluster_by}) AS {query}")
    print(f"{name:20} {spark.table(f'{g}.{name}').count():>12,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Keys
# MAGIC Unity Catalog records primary and foreign keys without enforcing them. They document the model, and
# MAGIC BI tools and Genie use them to join the tables correctly. Since nothing is enforced, uniqueness is
# MAGIC checked here first.

# COMMAND ----------

PRIMARY_KEYS = {"dim_zone": "zone_id", "dim_date": "date_key", "dim_payment": "payment_type_id"}
FOREIGN_KEYS = {
    "pickup_zone_id": "dim_zone",
    "dropoff_zone_id": "dim_zone",
    "pickup_date": "dim_date",
    "payment_type_id": "dim_payment",
}
for table, key in PRIMARY_KEYS.items():
    df = spark.table(f"{g}.{table}")
    assert df.count() == df.select(key).distinct().count(), f"{table}.{key} is not unique"
    spark.sql(f"ALTER TABLE {g}.{table} ALTER COLUMN {key} SET NOT NULL")
    spark.sql(f"ALTER TABLE {g}.{table} ADD CONSTRAINT {table}_pk PRIMARY KEY ({key})")
for column, table in FOREIGN_KEYS.items():
    orphans = spark.table(f"{g}.fact_trips").join(
        spark.table(f"{g}.{table}").select(PRIMARY_KEYS[table]),
        on=spark.table(f"{g}.fact_trips")[column] == spark.table(f"{g}.{table}")[PRIMARY_KEYS[table]],
        how="left_anti",
    )
    assert orphans.isEmpty(), f"fact_trips.{column} has values that are absent from {table}"
    spark.sql(
        f"ALTER TABLE {g}.fact_trips ADD CONSTRAINT fact_{column}_fk FOREIGN KEY ({column}) REFERENCES {g}.{table}"
    )

# COMMAND ----------

# MAGIC %md
# MAGIC ## Question 1 · Where and when is the demand?

# COMMAND ----------

display(
    spark.sql(f"""
SELECT z.borough, z.zone_name, sum(d.trips) AS trips, round(sum(d.revenue)) AS revenue_usd
FROM {g}.demand_zone_hour d JOIN {g}.dim_zone z ON z.zone_id = d.pickup_zone_id
GROUP BY ALL ORDER BY trips DESC LIMIT 10
""")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Question 2 · What changed after 5 January 2025?

# COMMAND ----------

display(spark.table(f"{g}.congestion_impact").orderBy("year", "month", "touches_congestion_zone"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Question 4 · Which rows are doubtful, and why?

# COMMAND ----------

display(spark.table(f"{g}.quality_by_month").orderBy("source_month", "rule"))
