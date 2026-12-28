# Databricks notebook source
# MAGIC %md
# MAGIC # Step 11 · End-to-end checks
# MAGIC Compares every layer with the one before it, month by month. All results are saved in
# MAGIC `ops.quality_results`; one failed check stops the job.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.dropdown("layer_set", "pipeline", ["pipeline", "lab"])
dbutils.widgets.text("max_quarantine_share", "0.10")

# COMMAND ----------

import os
import sys
import uuid

sys.path.append(os.path.abspath("../src"))

from pyspark.sql import functions as F

from taxi.checks import monthly_checks
from taxi.config import Lakehouse

layer_set = dbutils.widgets.get("layer_set")
lake = Lakehouse(dbutils.widgets.get("catalog"), lab=layer_set == "lab")

# COMMAND ----------

results = spark.sql(monthly_checks(lake, float(dbutils.widgets.get("max_quarantine_share")))).select(
    F.lit(str(uuid.uuid4())).alias("run_id"),
    F.current_timestamp().alias("checked_at"),
    F.lit(layer_set).alias("layer_set"),
    "source_month",
    "check_name",
    "passed",
    F.col("observed").cast("double"),
    F.col("expected").cast("double"),
    "details",
)
results.write.mode("append").saveAsTable(f"{lake.ops}.quality_results")

# COMMAND ----------

latest = spark.sql(f"""
SELECT * EXCEPT (run_id) FROM {lake.ops}.quality_results
WHERE layer_set = '{layer_set}' AND checked_at = (
  SELECT max(checked_at) FROM {lake.ops}.quality_results WHERE layer_set = '{layer_set}')
ORDER BY passed, source_month, check_name
""")
display(latest)
failed = latest.where("NOT passed").collect()
total = latest.count()
assert total > 0, "No check was run"
if failed:
    lines = [f"{r.source_month} {r.check_name}: observed {r.observed}, expected {r.expected}" for r in failed]
    raise AssertionError(f"{len(failed)} of {total} checks failed\n" + "\n".join(lines))
print(f"{total} checks passed")
