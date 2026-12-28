# Databricks notebook source
# MAGIC %md
# MAGIC # Step 6 · Silver, written by hand
# MAGIC Types, checks and de-duplicates the trips. Rows that break a rule go to quarantine with the reason.
# MAGIC The zones keep their history.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.dropdown("rebuild", "false", ["true", "false"])

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from pyspark.sql import functions as F
from pyspark.sql.window import Window

from taxi.config import Lakehouse
from taxi.transform import clean_trips, flag_trips, quarantined_trips, valid_trips
from taxi.zones import clean_zones, close_and_open_versions

lake = Lakehouse(dbutils.widgets.get("catalog"), lab=True)

# COMMAND ----------

# MERGE only adds rows. After a change of rules, the tables must be rebuilt from Bronze, which is the
# reason why Bronze keeps everything.
if dbutils.widgets.get("rebuild") == "true":
    for table in ("trips", "trips_quarantine"):
        spark.sql(f"DROP TABLE IF EXISTS {lake.silver}.{table}")

# COMMAND ----------

flagged = flag_trips(clean_trips(spark.table(f"{lake.bronze}.trips_raw")))

# Keep one row per fingerprint. The month is part of the key, which also lets MERGE skip files.
one_per_trip = Window.partitionBy("source_month", "trip_id").orderBy("_ingested_at")
unique_valid = (
    valid_trips(flagged).withColumn("copy_number", F.row_number().over(one_per_trip)).where("copy_number = 1")
).drop("copy_number")


def merge_new_rows(rows, table: str, cluster_by: str, keys: tuple[str, ...]) -> None:
    """Insert only the rows whose key is not in the table yet."""
    rows.createOrReplaceTempView("incoming")
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} CLUSTER BY ({cluster_by}) AS SELECT * FROM incoming WHERE false")
    condition = " AND ".join(f"t.{key} = s.{key}" for key in keys)
    spark.sql(f"MERGE INTO {table} t USING incoming s ON {condition} WHEN NOT MATCHED THEN INSERT *")


# COMMAND ----------

merge_new_rows(unique_valid, f"{lake.silver}.trips", "pickup_at, pickup_zone_id", ("source_month", "trip_id"))

# COMMAND ----------

# Two rejected rows can be identical, and each one must be counted. The copy number keeps them apart.
rejected = quarantined_trips(flagged).withColumn("copy_number", F.row_number().over(one_per_trip))
merge_new_rows(rejected, f"{lake.silver}.trips_quarantine", "source_month", ("source_month", "trip_id", "copy_number"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Zones with history (type 2)
# MAGIC The TLC list never changes in practice, so three **simulated** corrections are applied to practise.
# MAGIC They live in the lab schemas only and never reach a business result.

# COMMAND ----------

history = f"{lake.silver}.zones_history_simule"
clean_zones(spark.table(f"{lake.bronze}.zones_raw")).createOrReplaceTempView("zones")
spark.sql(f"""
CREATE OR REPLACE TABLE {history} COMMENT 'Zones with SIMULATED corrections, for practice only' AS
SELECT zone_id, borough, zone_name, service_zone,
       DATE'2024-01-01' AS valid_from, CAST(NULL AS DATE) AS valid_to, true AS is_current
FROM zones
""")

changes = spark.read.csv(
    lake.simulated_zone_changes,
    header=True,
    schema="effective_date DATE, zone_id INT, borough STRING, zone_name STRING, service_zone STRING",
)
# Changes are applied in date order: a zone may change several times.
for day in [r.effective_date for r in changes.select("effective_date").distinct().orderBy("effective_date").collect()]:
    changes.where(F.col("effective_date") == day).createOrReplaceTempView("zone_changes")
    spark.sql(close_and_open_versions(history, "zone_changes"))

display(spark.table(history).where("zone_id IN (7, 43)").orderBy("zone_id", "valid_from"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Balance: no row disappears

# COMMAND ----------

balance = spark.sql(f"""
WITH b AS (SELECT source_month, count(*) AS bronze FROM {lake.bronze}.trips_raw GROUP BY source_month),
     s AS (SELECT source_month, count(*) AS silver FROM {lake.silver}.trips GROUP BY source_month),
     q AS (SELECT source_month, count(*) AS quarantine FROM {lake.silver}.trips_quarantine GROUP BY source_month)
SELECT source_month, bronze, silver, coalesce(quarantine, 0) AS quarantine,
       bronze - silver - coalesce(quarantine, 0) AS duplicates_removed
FROM b JOIN s USING (source_month) LEFT JOIN q USING (source_month) ORDER BY source_month
""")
display(balance)
duplicates = valid_trips(flagged).groupBy("source_month", "trip_id").count().agg(F.sum(F.col("count") - 1)).first()[0]
removed = balance.agg(F.sum("duplicates_removed")).first()[0]
assert removed == duplicates, f"{removed} rows missing, but {duplicates} duplicates found"
print(f"Balanced: {duplicates} duplicate(s) removed, nothing else is missing")
