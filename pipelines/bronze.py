"""Bronze: files as they are, plus their origin."""

import sys

sys.path.append(spark.conf.get("taxi.src_path"))

from pyspark import pipelines as dp
from pyspark.sql import functions as F

from taxi.bronze import TRIP_HINTS, ZONE_COLUMNS, trips_reader_options, with_provenance
from taxi.config import Lakehouse
from taxi.schemas import LOCAL_TIME_FEATURE

lake = Lakehouse(spark.conf.get("taxi.catalog"))


@dp.table(
    name=f"{lake.bronze}.trips_raw",
    comment="Yellow taxi trips exactly as published by the TLC, with the source file and the load time",
    table_properties={"quality": "bronze"} | LOCAL_TIME_FEATURE,
    cluster_by=["source_month"],
)
@dp.expect("nothing_rescued", "_rescued_data IS NULL")
def trips_raw():
    source = (
        spark.readStream.format("cloudFiles")
        .options(**trips_reader_options())
        .option("cloudFiles.schemaHints", TRIP_HINTS)
        .load(f"{lake.landing}/trips/")
    )
    return with_provenance(source)


@dp.table(name=f"{lake.bronze}.zones_raw", comment="TLC taxi zone lookup, as published")
def zones_raw():
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("header", "true")
        .schema(ZONE_COLUMNS)
        .load(f"{lake.landing}/zones/")
        .select("*", F.col("_metadata.file_path").alias("_source_file"), F.current_timestamp().alias("_ingested_at"))
    )


@dp.materialized_view(
    name=f"{lake.bronze}.congestion_zones",
    comment="Zones of the Congestion Relief Zone, from data.ny.gov (dataset yfdc-w5jh)",
)
def congestion_zones():
    return spark.read.csv(lake.congestion_zones_file, header=True, schema="zone_id INT")
