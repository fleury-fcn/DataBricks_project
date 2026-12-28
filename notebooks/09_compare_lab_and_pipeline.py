# Databricks notebook source
# MAGIC %md
# MAGIC # Step 9 · Same data, two ways of building it
# MAGIC The hand-written layers and the declarative pipeline read the same files. Their results must be
# MAGIC identical, table by table.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from pyspark.sql import functions as F

from taxi.config import Lakehouse

lab = Lakehouse(dbutils.widgets.get("catalog"), lab=True)
main = Lakehouse(dbutils.widgets.get("catalog"))

# Technical columns differ by nature: they hold the load time.
IGNORED = {"_ingested_at", "_source_file", "copy_number"}
TABLES = [("silver", t) for t in ("trips", "trips_quarantine")] + [
    ("gold", t)
    for t in (
        "dim_zone",
        "dim_date",
        "dim_payment",
        "fact_trips",
        "kpi_daily",
        "demand_zone_hour",
        "congestion_impact",
        "quality_by_month",
    )
]

# COMMAND ----------


def normalised(table: str, columns: list[str]):
    """Round decimals: a sum of floating numbers depends on the order in which rows are read."""
    df = spark.table(table)
    kinds = dict(df.dtypes)
    return df.select([F.round(c, 4).alias(c) if kinds[c] == "double" else F.col(c) for c in columns])


rows = []
for layer, name in TABLES:
    left, right = f"{getattr(lab, layer)}.{name}", f"{getattr(main, layer)}.{name}"
    columns = [c for c in spark.table(left).columns if c not in IGNORED]
    other = {c for c in spark.table(right).columns if c not in IGNORED}
    assert set(columns) == other, f"{name}: columns differ: {set(columns) ^ other}"
    a, b = normalised(left, columns), normalised(right, columns)
    rows.append((f"{layer}.{name}", a.count(), b.count(), a.exceptAll(b).count(), b.exceptAll(a).count()))

report = spark.createDataFrame(
    rows, "table_name STRING, lab_rows BIGINT, pipeline_rows BIGINT, only_in_lab BIGINT, only_in_pipeline BIGINT"
)
report.write.mode("overwrite").saveAsTable(f"{main.ops}.lab_vs_pipeline")
display(report)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Zone history: hand-written MERGE against AUTO CDC

# COMMAND ----------

by_hand = spark.table(f"{lab.silver}.zones_history_simule").select(
    "zone_id", "borough", "zone_name", "service_zone", "valid_from", "valid_to"
)
auto = spark.table(f"{lab.silver}.zones_history_simule_auto_cdc").select(
    "zone_id",
    "borough",
    "zone_name",
    "service_zone",
    F.col("__START_AT").alias("valid_from"),
    F.col("__END_AT").alias("valid_to"),
)
difference = by_hand.exceptAll(auto).count() + auto.exceptAll(by_hand).count()
print(f"{by_hand.count()} versions by hand, {auto.count()} with AUTO CDC, {difference} difference(s)")

# COMMAND ----------

different = report.where("only_in_lab + only_in_pipeline > 0").collect()
assert not different, f"Tables that differ: {[r.table_name for r in different]}"
assert difference == 0, "The two zone histories differ"
print("Identical")
