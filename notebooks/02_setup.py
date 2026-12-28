# Databricks notebook source
# MAGIC %md
# MAGIC # Step 2 · Foundations
# MAGIC Creates the catalog, schemas, volumes and operations tables. Every statement is idempotent, so this
# MAGIC notebook can run before each deployment without harm.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.dropdown("with_lab", "true", ["true", "false"])

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from taxi.config import Lakehouse

lake = Lakehouse(dbutils.widgets.get("catalog"))
with_lab = dbutils.widgets.get("with_lab") == "true"

# COMMAND ----------

# On a serverless workspace, a catalog created without a location uses Databricks default storage.
spark.sql(f"CREATE CATALOG IF NOT EXISTS {lake.catalog} COMMENT 'NYC Taxi Lakehouse'")

SCHEMAS = {
    "landing": "Files exactly as published by the TLC",
    "bronze": "Raw rows in Delta, plus their origin",
    "silver": "Typed, checked and de-duplicated trips; rejected rows in quarantine",
    "gold": "Star schema and indicators, the only layer users query",
    "ml": "Features, predictions and models",
    "ops": "Ingestion audit and quality results",
}
LAB_SCHEMAS = {
    "lab_bronze": "Hand-written Bronze (steps 5 to 8), kept to compare with the pipeline",
    "lab_silver": "Hand-written Silver (steps 5 to 8), kept to compare with the pipeline",
    "lab_gold": "Hand-written Gold (steps 5 to 8), kept to compare with the pipeline",
}

for name, comment in (SCHEMAS | (LAB_SCHEMAS if with_lab else {})).items():
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lake.catalog}.{name} COMMENT '{comment}'")

for volume, comment in {
    "raw_files": "Source files, one folder per month",
    "checkpoints": "Auto Loader state: which files were already read",
}.items():
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {lake.catalog}.landing.{volume} COMMENT '{comment}'")

# COMMAND ----------

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {lake.ops}.ingestion_audit (
  dataset STRING NOT NULL COMMENT 'trips or zones',
  source_month STRING COMMENT 'YYYY-MM, null for the zone lookup',
  file_name STRING NOT NULL,
  source_url STRING,
  landing_path STRING,
  size_bytes BIGINT,
  row_count BIGINT COMMENT 'Read from the Parquet footer: the reference for every reconciliation',
  status STRING COMMENT 'downloaded, already_present or not_published',
  first_loaded_at TIMESTAMP,
  checked_at TIMESTAMP
) COMMENT 'One row per source file'
""")

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {lake.ops}.quality_results (
  run_id STRING,
  checked_at TIMESTAMP,
  layer_set STRING COMMENT 'pipeline or lab',
  source_month STRING,
  check_name STRING,
  passed BOOLEAN,
  observed DOUBLE,
  expected DOUBLE,
  details STRING
) COMMENT 'One row per check and per month, appended at every run'
""")

# COMMAND ----------

display(spark.sql(f"SHOW SCHEMAS IN {lake.catalog}"))
