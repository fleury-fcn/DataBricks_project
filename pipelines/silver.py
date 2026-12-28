"""Silver: typed, checked and unique trips. What is rejected goes to quarantine with the reason."""

import sys

sys.path.append(spark.conf.get("taxi.src_path"))

from pyspark import pipelines as dp

from taxi.config import Lakehouse
from taxi.quality import QUARANTINE_RULES, WARNING_RULES
from taxi.schemas import LOCAL_TIME_FEATURE
from taxi.transform import clean_trips, flag_trips, quarantined_trips, valid_trips
from taxi.zones import clean_zones

lake = Lakehouse(spark.conf.get("taxi.catalog"))


@dp.temporary_view(name="trips_flagged", comment="Every trip with the list of rules it breaks")
@dp.expect_all(QUARANTINE_RULES | WARNING_RULES)  # only counts: the pipeline page shows one line per rule
def trips_flagged():
    return flag_trips(clean_trips(spark.readStream.table(f"{lake.bronze}.trips_raw")))


@dp.temporary_view(name="trips_valid")
def trips_valid():
    return valid_trips(spark.readStream.table("trips_flagged"))


# AUTO CDC keeps one row per key. Two identical rows, or a file published again, therefore never create a
# duplicate. The month is part of the key so that the merge only touches the files of that month.
dp.create_streaming_table(
    name=f"{lake.silver}.trips",
    comment="Valid trips, one row per trip",
    table_properties={"quality": "silver"} | LOCAL_TIME_FEATURE,
    cluster_by=["source_month", "pickup_at"],
    expect_all_or_fail={"has_a_key": "trip_id IS NOT NULL AND source_month IS NOT NULL"},
)
dp.create_auto_cdc_flow(
    target=f"{lake.silver}.trips",
    source="trips_valid",
    keys=["source_month", "trip_id"],
    sequence_by="_ingested_at",
    stored_as_scd_type=1,
)


@dp.table(
    name=f"{lake.silver}.trips_quarantine",
    comment="Rejected trips, with the names of the rules they break",
    table_properties={"quality": "quarantine"} | LOCAL_TIME_FEATURE,
    cluster_by=["source_month"],
)
def trips_quarantine():
    return quarantined_trips(spark.readStream.table("trips_flagged"))


@dp.temporary_view(name="zones_clean")
def zones_clean():
    return clean_zones(spark.readStream.table(f"{lake.bronze}.zones_raw"), keep=("_ingested_at",))


dp.create_streaming_table(
    name=f"{lake.silver}.zones_history",
    comment="Taxi zones with their history. The current version has no __END_AT",
)
dp.create_auto_cdc_flow(
    target=f"{lake.silver}.zones_history",
    source="zones_clean",
    keys=["zone_id"],
    sequence_by="_ingested_at",
    stored_as_scd_type=2,
    except_column_list=["_ingested_at"],
)
