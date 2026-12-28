# Databricks notebook source
# MAGIC %md
# MAGIC # Step 7 · Delta Lake in depth
# MAGIC Works on a copy, so mistakes are welcome. Each section ends with a check that proves the point.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")

# COMMAND ----------

import os
import sys
import time

sys.path.append(os.path.abspath("../src"))

from taxi.config import Lakehouse
from taxi.delta_utils import sql_with_retry

lake = Lakehouse(dbutils.widgets.get("catalog"), lab=True)
COPY = f"{lake.silver}.trips_playground"


def rows(clause: str = "") -> int:
    return spark.sql(f"SELECT count(*) FROM {COPY} {clause}").first()[0]


def version() -> int:
    return spark.sql(f"DESCRIBE HISTORY {COPY} LIMIT 1").first()["version"]


# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. A table is a list of versions
# MAGIC Every write adds one JSON file to the transaction log. `DESCRIBE HISTORY` reads that log.

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {COPY} TBLPROPERTIES (delta.enableChangeDataFeed = true) AS
SELECT * EXCEPT (warnings) FROM {lake.silver}.trips WHERE source_month = '2024-01'
""")
start_version, start_rows = version(), rows()
print(f"Version {start_version}: {start_rows:,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. A mistake, and how to undo it
# MAGIC Databricks compacts small files in the background just after a write. That commit can get in before
# MAGIC ours, and Delta then refuses ours with `ConcurrentWriteException`. `sql_with_retry` tries again.

# COMMAND ----------

sql_with_retry(spark, f"DELETE FROM {COPY} WHERE payment_type_id = 1")  # oops: every card payment is gone
print(f"After the mistake: {rows():,} rows")
print(f"The previous version is still readable: {rows(f'VERSION AS OF {start_version}'):,} rows")

sql_with_retry(spark, f"RESTORE TABLE {COPY} TO VERSION AS OF {start_version}")
assert rows() == start_rows
print(f"After RESTORE: {rows():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Change Data Feed: read only what changed
# MAGIC Useful to refresh a downstream table without reading everything again.

# COMMAND ----------

before = version()
sql_with_retry(spark, f"UPDATE {COPY} SET passenger_count = 1 WHERE passenger_count IS NULL AND pickup_zone_id = 7")
changes = spark.sql(f"""
SELECT _change_type, count(*) AS rows FROM table_changes('{COPY}', {before + 1}) GROUP BY _change_type
""")
display(changes)
kinds = {r["_change_type"]: r["rows"] for r in changes.collect()}
assert kinds["update_preimage"] == kinds["update_postimage"], "Each update keeps the row before and after"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Liquid clustering: does it help here?
# MAGIC The same rows are stored twice: shuffled, then clustered by zone. The same query reads both. The
# MAGIC number of files read is in the query profile; here we compare the time and the layout.

# COMMAND ----------

SHUFFLED, CLUSTERED = f"{COPY}_shuffled", f"{COPY}_clustered"
source = f"SELECT * EXCEPT (warnings) FROM {lake.silver}.trips"
spark.sql(f"CREATE OR REPLACE TABLE {SHUFFLED} AS {source} DISTRIBUTE BY rand()")
spark.sql(f"CREATE OR REPLACE TABLE {CLUSTERED} CLUSTER BY (pickup_zone_id) AS {source}")
sql_with_retry(spark, f"OPTIMIZE {CLUSTERED} FULL")

QUERY = "SELECT count(*), sum(total_amount) FROM {t} WHERE pickup_zone_id = 7"


def median_seconds(table: str) -> float:
    durations = []
    for i in range(5):
        start = time.perf_counter()
        # The comment changes the text of the query, so the result cache cannot answer.
        spark.sql(QUERY.format(t=table) + f" -- run {i} {start}").collect()
        durations.append(time.perf_counter() - start)
    return sorted(durations)[2]


results = []
for name, table in {"shuffled": SHUFFLED, "clustered": CLUSTERED}.items():
    detail = spark.sql(f"DESCRIBE DETAIL {table}").first()
    results.append((name, detail["numFiles"], round(detail["sizeInBytes"] / 1e6, 1), round(median_seconds(table), 3)))
measures = spark.createDataFrame(results, "layout STRING, files BIGINT, size_mb DOUBLE, median_seconds DOUBLE")
measures.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{lake.ops}.clustering_measures")
display(measures)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. VACUUM removes the files of old versions
# MAGIC After the retention period (7 days by default), time travel to those versions is no longer possible.
# MAGIC The dry run lists what would be deleted, without deleting anything.

# COMMAND ----------

display(spark.sql(f"VACUUM {COPY} DRY RUN"))
display(spark.sql(f"DESCRIBE HISTORY {COPY}"))

# COMMAND ----------

for table in (SHUFFLED, CLUSTERED):
    spark.sql(f"DROP TABLE {table}")
