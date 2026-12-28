"""Lab only: the zone history of step 6, rebuilt with AUTO CDC on the same SIMULATED corrections."""

import sys

sys.path.append(spark.conf.get("taxi.src_path"))

from pyspark import pipelines as dp
from pyspark.sql import functions as F

from taxi.config import Lakehouse
from taxi.zones import clean_zones

lake = Lakehouse(spark.conf.get("taxi.catalog"), lab=True)

if spark.conf.get("taxi.with_lab") == "true":

    @dp.temporary_view(name="zones_initial")
    def zones_initial():
        raw = spark.readStream.table(f"{lake.catalog}.bronze.zones_raw")
        return clean_zones(raw).withColumn("effective_date", F.to_date(F.lit("2024-01-01")))

    @dp.temporary_view(name="zones_corrections_simule")
    def zones_corrections_simule():
        return (
            spark.readStream.format("cloudFiles")
            .option("cloudFiles.format", "csv")
            .option("header", "true")
            .schema("effective_date DATE, zone_id INT, borough STRING, zone_name STRING, service_zone STRING")
            .load(lake.simulated_zone_changes)
        )

    target = f"{lake.silver}.zones_history_simule_auto_cdc"
    dp.create_streaming_table(name=target, comment="Zones with SIMULATED corrections, for practice only")
    for source in ("zones_initial", "zones_corrections_simule"):
        dp.create_auto_cdc_flow(
            name=f"from_{source}",
            target=target,
            source=source,
            keys=["zone_id"],
            sequence_by="effective_date",
            stored_as_scd_type=2,
            except_column_list=["effective_date"],
        )
