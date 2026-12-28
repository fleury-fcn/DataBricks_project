"""Raw files to Bronze. The same options serve the notebook (lot B) and the pipeline (lot C)."""

from __future__ import annotations

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

# Types are pinned to the ones the TLC uses. A value that does not fit is not lost: Auto Loader puts it in
# the _rescued_data column, which must stay empty (see the quality checks).
TRIP_HINTS = ", ".join(
    [
        "VendorID INT",
        "passenger_count BIGINT",
        "RatecodeID BIGINT",
        "PULocationID INT",
        "DOLocationID INT",
        "payment_type BIGINT",
    ]
)

ZONE_COLUMNS = "LocationID INT, Borough STRING, Zone STRING, service_zone STRING"


def trips_reader_options(schema_location: str | None = None) -> dict[str, str]:
    """Auto Loader options. The pipeline manages the schema location itself, a notebook must give one."""
    options = {
        "cloudFiles.format": "parquet",
        "cloudFiles.schemaEvolutionMode": "addNewColumns",
        "cloudFiles.partitionColumns": "",
    }
    if schema_location:
        options["cloudFiles.schemaLocation"] = schema_location
    return options


def source_month(file_name: Column) -> Column:
    return F.regexp_extract(file_name, r"(\d{4}-\d{2})", 1)


def with_provenance(df: DataFrame) -> DataFrame:
    """Add where each row comes from and when it arrived."""
    return df.select(
        "*",
        source_month(F.col("_metadata.file_name")).alias("source_month"),
        F.col("_metadata.file_path").alias("_source_file"),
        F.current_timestamp().alias("_ingested_at"),
    )
