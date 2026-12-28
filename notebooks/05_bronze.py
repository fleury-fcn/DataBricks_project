# Databricks notebook source
# MAGIC %md
# MAGIC # Step 5 · Bronze, written by hand
# MAGIC Loads the landing files into Delta tables with Auto Loader and `COPY INTO`. Nothing is corrected
# MAGIC here: Bronze is a faithful copy, plus the origin of each row.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from pyspark.sql import functions as F

from taxi.bronze import TRIP_HINTS, trips_reader_options, with_provenance
from taxi.config import Lakehouse

lake = Lakehouse(dbutils.widgets.get("catalog"), lab=True)
TARGET = f"{lake.bronze}.trips_raw"
CHECKPOINT = f"{lake.checkpoints}/lab_trips"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Trips with Auto Loader
# MAGIC The checkpoint remembers every file already read. `availableNow` reads what is new, then stops, so no
# MAGIC compute stays on between two loads.
# MAGIC
# MAGIC When a new column appears, Auto Loader saves the new schema and **stops with an error, on purpose**. The
# MAGIC next start uses the new schema. This is what happens between the 2024 files and January 2025: on its
# MAGIC very first run this task fails once, and the job starts it again (`max_retries` in the job file).

# COMMAND ----------


def load_trips(file_pattern: str) -> None:
    source = (
        spark.readStream.format("cloudFiles")
        .options(**trips_reader_options(schema_location=f"{CHECKPOINT}/schema"))
        .option("cloudFiles.schemaHints", TRIP_HINTS)
        .option("pathGlobFilter", file_pattern)
        .load(f"{lake.landing}/trips/")
    )
    query = (
        with_provenance(source)
        .writeStream.option("checkpointLocation", f"{CHECKPOINT}/state")
        .option("mergeSchema", "true")
        .trigger(availableNow=True)
        .toTable(TARGET)
    )
    query.awaitTermination()


def rows() -> int:
    return spark.table(TARGET).count() if spark.catalog.tableExists(TARGET) else 0


# COMMAND ----------

before = rows()
load_trips("yellow_tripdata_2024-*.parquet")
after_2024 = rows()
print(f"2024 files: +{after_2024 - before:,} rows")

# COMMAND ----------

load_trips("yellow_tripdata_*.parquet")
print(f"All other files: +{rows() - after_2024:,} rows")
print("cbd_congestion_fee" in spark.table(TARGET).columns, "<- the 2025 column is now in the table")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Proof that a second run adds nothing

# COMMAND ----------

count = rows()
load_trips("yellow_tripdata_*.parquet")
assert rows() == count, "A second run must not add any row"
print(f"Second run: +0 rows, still {count:,}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Zones with COPY INTO
# MAGIC `COPY INTO` is the SQL cousin of Auto Loader. It also skips files it already loaded and suits a few
# MAGIC small files. Auto Loader scales better and follows schema changes.

# COMMAND ----------

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {lake.bronze}.zones_raw (
  LocationID INT, Borough STRING, Zone STRING, service_zone STRING, _source_file STRING, _ingested_at TIMESTAMP
) COMMENT 'TLC zone lookup, as published'
""")
display(
    spark.sql(f"""
COPY INTO {lake.bronze}.zones_raw
FROM (
  SELECT LocationID::INT, Borough, Zone, service_zone, _metadata.file_path AS _source_file,
         current_timestamp() AS _ingested_at
  FROM '{lake.landing}/zones/'
)
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true')
""")
)

# COMMAND ----------

display(
    spark.table(TARGET)
    .groupBy("source_month")
    .agg(F.count("*").alias("rows"), F.count("_rescued_data").alias("rescued"), F.max("_ingested_at").alias("loaded"))
    .orderBy("source_month")
)
