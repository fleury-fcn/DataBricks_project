# Databricks notebook source
# MAGIC %md
# MAGIC # Step 3 · Download the source files
# MAGIC Brings the requested months from the TLC website to the `landing` volume and records each file in
# MAGIC `ops.ingestion_audit`. Months already present are skipped.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.text("months", "2024-01:2024-03,2025-01")
dbutils.widgets.dropdown("with_lab", "true", ["true", "false"])

# COMMAND ----------

import os
import shutil
import sys

sys.path.append(os.path.abspath("../src"))

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from taxi.config import Lakehouse, parse_months
from taxi.ingestion import fetch_trips, fetch_zones

lake = Lakehouse(dbutils.widgets.get("catalog"))
months = parse_months(dbutils.widgets.get("months"))
print(f"{len(months)} month(s): {months[0]} to {months[-1]}")

# COMMAND ----------

session = requests.Session()
retries = Retry(total=4, backoff_factor=2, status_forcelist=[500, 502, 503, 504])
session.mount("https://", HTTPAdapter(max_retries=retries))

results = [fetch_zones(session, lake.landing)]
for month in months:
    results.append(fetch_trips(session, lake.landing, month))
    print(month, results[-1].status, f"{results[-1].size_bytes / 1e6:.1f} MB", results[-1].row_count)

# COMMAND ----------

# Small files that are versioned with the code: the official list of congestion zones and, for the lab
# only, three simulated zone corrections.
references = {"../data/reference/congestion_zones.csv": lake.congestion_zones_file}
if dbutils.widgets.get("with_lab") == "true":
    references["../data/simulated/zone_changes_simule.csv"] = f"{lake.simulated_zone_changes}zone_changes_simule.csv"
for source, target in references.items():
    with open(source, "rb") as file:
        content = file.read()
    if not os.path.exists(target) or open(target, "rb").read() != content:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target)
        print("copied", target)

# COMMAND ----------

schema = """dataset STRING, source_month STRING, file_name STRING, source_url STRING, landing_path STRING,
            size_bytes BIGINT, row_count BIGINT, status STRING, checked_at TIMESTAMP"""
spark.createDataFrame([r.as_dict() for r in results], schema).createOrReplaceTempView("checked_files")

spark.sql(f"""
MERGE INTO {lake.ops}.ingestion_audit AS t
USING checked_files AS s
ON t.dataset = s.dataset AND t.file_name = s.file_name
WHEN MATCHED AND s.status <> 'not_published' THEN UPDATE SET
  size_bytes = s.size_bytes, row_count = s.row_count, status = s.status, checked_at = s.checked_at,
  first_loaded_at = coalesce(t.first_loaded_at, s.checked_at)
WHEN MATCHED THEN UPDATE SET status = s.status, checked_at = s.checked_at
WHEN NOT MATCHED THEN INSERT
  (dataset, source_month, file_name, source_url, landing_path, size_bytes, row_count, status,
   first_loaded_at, checked_at)
  VALUES (s.dataset, s.source_month, s.file_name, s.source_url, s.landing_path, s.size_bytes, s.row_count, s.status,
          CASE WHEN s.status <> 'not_published' THEN s.checked_at END, s.checked_at)
""")

# COMMAND ----------

display(spark.table(f"{lake.ops}.ingestion_audit").orderBy("dataset", "source_month"))
new_files = sum(r.status == "downloaded" for r in results)
dbutils.jobs.taskValues.set("new_files", new_files)
print(f"{new_files} new file(s)")
