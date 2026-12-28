# Databricks notebook source
# MAGIC %md
# MAGIC # Step 4 · Explore the data and set the quality rules
# MAGIC Every threshold in `src/taxi/quality.py` comes from a number measured here. The profile is saved in
# MAGIC `ops.source_profile`, so the choice can be checked again later.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from pyspark.sql import functions as F

from taxi.bronze import source_month
from taxi.config import Lakehouse
from taxi.schemas import CLEAN_NAMES
from taxi.transform import clean_trips

lake = Lakehouse(dbutils.widgets.get("catalog"))

raw = (
    spark.read.option("mergeSchema", "true")
    .option("recursiveFileLookup", "true")
    .parquet(f"{lake.landing}/trips/")
    .withColumns(
        {
            "source_month": source_month(F.col("_metadata.file_name")),
            "_source_file": F.col("_metadata.file_path"),
            "_ingested_at": F.current_timestamp(),
        }
    )
)
clean_trips(raw).createOrReplaceTempView("trips")
display(spark.table("trips").limit(100))

# COMMAND ----------

# MAGIC %md
# MAGIC ## How often does each suspicious situation occur?

# COMMAND ----------

SITUATIONS = {
    "dropoff_not_after_pickup": "dropoff_at <= pickup_at",
    "pickup_outside_file_month": "date_format(pickup_at, 'yyyy-MM') <> source_month",
    "distance_zero_or_less": "trip_distance_mi <= 0",
    "distance_over_100_mi": "trip_distance_mi > 100",
    "duration_over_3_h": "trip_duration_min > 180",
    "speed_over_80_mph": "trip_duration_min > 0 AND trip_distance_mi / (trip_duration_min / 60) > 80",
    "total_negative": "total_amount < 0",
    "total_zero": "total_amount = 0",
    "total_over_1000_usd": "total_amount > 1000",
    "passengers_missing_or_zero": "coalesce(passenger_count, 0) <= 0",
    "zone_unknown": "pickup_zone_id > 263 OR dropoff_zone_id > 263",
    "payment_flex_fare": "payment_type_id = 0",
}
counts = ", ".join(f"count_if({condition}) AS {name}" for name, condition in SITUATIONS.items())
names = ", ".join(f"'{name}', {name}" for name in SITUATIONS)
spark.sql(f"""
CREATE OR REPLACE TABLE {lake.ops}.source_profile AS
WITH wide AS (SELECT source_month, count(*) AS total_rows, {counts} FROM trips GROUP BY source_month)
SELECT source_month, total_rows, situation, rows, rows / total_rows AS share
FROM wide LATERAL VIEW stack({len(SITUATIONS)}, {names}) s AS situation, rows
""")
display(
    spark.sql(f"""
SELECT situation, sum(rows) AS rows, round(100 * sum(rows) / sum(total_rows), 3) AS percent
FROM {lake.ops}.source_profile GROUP BY situation ORDER BY rows DESC
""")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Where do real trips stop and errors begin?

# COMMAND ----------

display(
    spark.sql("""
SELECT 'distance_mi' AS measure, percentile(trip_distance_mi, array(0.5, 0.95, 0.99, 0.999, 0.9999)) AS p50_95_99_999_9999,
       max(trip_distance_mi) AS maximum FROM trips
UNION ALL
SELECT 'duration_min', percentile(trip_duration_min, array(0.5, 0.95, 0.99, 0.999, 0.9999)), max(trip_duration_min) FROM trips
UNION ALL
SELECT 'total_usd', percentile(total_amount, array(0.5, 0.95, 0.99, 0.999, 0.9999)), max(total_amount) FROM trips
""")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Negative amounts: errors or refunds?
# MAGIC A refund repeats the original trip with every amount negated.

# COMMAND ----------

display(
    spark.sql("""
SELECT count(*) AS negative_trips,
       count_if(EXISTS (
         SELECT 1 FROM trips p WHERE p.source_month = n.source_month AND p.pickup_at = n.pickup_at
           AND p.dropoff_at = n.dropoff_at AND p.pickup_zone_id = n.pickup_zone_id AND p.total_amount = -n.total_amount
       )) AS with_a_positive_twin
FROM trips n WHERE n.total_amount < 0
""")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Strictly identical rows

# COMMAND ----------

duplicates = (
    spark.table("trips")
    .groupBy("source_month", *CLEAN_NAMES)
    .count()
    .where("count > 1")
    .agg(F.sum(F.expr("count - 1")))
)
print("Duplicate rows:", duplicates.first()[0] or 0)
