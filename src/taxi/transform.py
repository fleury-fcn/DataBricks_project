"""Bronze to Silver logic. Plain DataFrame functions, with no table names inside."""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from taxi.quality import QUARANTINE_RULES, WARNING_RULES, failed_rules_sql
from taxi.schemas import CLEAN_NAMES, OPTIONAL_SOURCES, TRIP_COLUMNS, VENDORS_WITHOUT_DROPOFF_TIME


def clean_trips(bronze: DataFrame) -> DataFrame:
    """Rename and type the source columns, then add the month, the duration and a row fingerprint."""
    present = {c.lower() for c in bronze.columns}
    selected = []
    for col in TRIP_COLUMNS:
        if col.source.lower() in present:
            selected.append(F.col(col.source).cast(col.type).alias(col.clean))
        elif col.source in OPTIONAL_SOURCES:
            selected.append(F.lit(None).cast(col.type).alias(col.clean))
        else:
            raise ValueError(f"Column {col.source} is missing from the source")

    typed = bronze.select(*selected, "source_month", F.col("_source_file"), F.col("_ingested_at"))
    vendors = ", ".join(str(v) for v in VENDORS_WITHOUT_DROPOFF_TIME)
    typed = typed.withColumn("duration_is_known", F.expr(f"NOT (vendor_id IN ({vendors}) AND dropoff_at = pickup_at)"))
    return typed.withColumns(
        {
            # The TLC gives no trip identifier. The fingerprint covers every business column, so two rows
            # share it only when they are strictly identical.
            "trip_id": F.xxhash64(*CLEAN_NAMES),
            "trip_duration_min": F.expr(
                "CASE WHEN duration_is_known THEN timestampdiff(SECOND, pickup_at, dropoff_at) / 60.0D END"
            ),
        }
    )


def flag_trips(trips: DataFrame) -> DataFrame:
    """Add the list of broken rules to each row. No row is removed here."""
    return trips.withColumns(
        {
            "failed_rules": F.expr(failed_rules_sql(QUARANTINE_RULES)),
            "warnings": F.expr(failed_rules_sql(WARNING_RULES)),
        }
    )


def valid_trips(flagged: DataFrame) -> DataFrame:
    return flagged.where(F.size("failed_rules") == 0).drop("failed_rules")


def quarantined_trips(flagged: DataFrame) -> DataFrame:
    return flagged.where(F.size("failed_rules") > 0)
