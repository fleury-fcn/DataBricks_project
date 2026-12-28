"""Source columns, clean names and types for yellow taxi trips."""

from __future__ import annotations

from typing import NamedTuple


class Column(NamedTuple):
    source: str
    clean: str
    type: str
    comment: str


TRIP_COLUMNS: tuple[Column, ...] = (
    Column("VendorID", "vendor_id", "int", "Provider that sent the record"),
    Column("tpep_pickup_datetime", "pickup_at", "timestamp_ntz", "Meter on, New York local time"),
    Column("tpep_dropoff_datetime", "dropoff_at", "timestamp_ntz", "Meter off, New York local time"),
    Column("passenger_count", "passenger_count", "int", "Entered by the driver, often missing"),
    Column("trip_distance", "trip_distance_mi", "double", "Miles reported by the meter"),
    Column("RatecodeID", "rate_code_id", "int", "Final rate code"),
    Column("store_and_fwd_flag", "store_and_fwd_flag", "string", "Y when the record waited for a connection"),
    Column("PULocationID", "pickup_zone_id", "int", "TLC zone where the meter started"),
    Column("DOLocationID", "dropoff_zone_id", "int", "TLC zone where the meter stopped"),
    Column("payment_type", "payment_type_id", "int", "How the passenger paid"),
    Column("fare_amount", "fare_amount", "double", "Time-and-distance fare, USD"),
    Column("extra", "extra_amount", "double", "Miscellaneous extras, USD"),
    Column("mta_tax", "mta_tax", "double", "MTA tax, USD"),
    Column("tip_amount", "tip_amount", "double", "Card tips only, cash tips are not recorded, USD"),
    Column("tolls_amount", "tolls_amount", "double", "Tolls, USD"),
    Column("improvement_surcharge", "improvement_surcharge", "double", "Improvement surcharge, USD"),
    Column("total_amount", "total_amount", "double", "Total charged, without cash tips, USD"),
    Column("congestion_surcharge", "congestion_surcharge", "double", "New York State surcharge, USD"),
    Column("Airport_fee", "airport_fee", "double", "LaGuardia and JFK pickups, USD"),
    Column("cbd_congestion_fee", "cbd_congestion_fee", "double", "Congestion zone fee, from 5 January 2025, USD"),
)

CLEAN_NAMES: tuple[str, ...] = tuple(c.clean for c in TRIP_COLUMNS)

# The fee did not exist before 2025, so it is the only column a file may legitimately lack.
OPTIONAL_SOURCES: frozenset[str] = frozenset({"cbd_congestion_fee"})

# Vendor 7 repeats the pickup time as dropoff time in every one of its trips, since its first ones in
# December 2024. Distances and amounts are normal, so the trips are kept and only their duration is unknown.
VENDORS_WITHOUT_DROPOFF_TIME: tuple[int, ...] = (7,)

# Trip times are New York local times without a zone (TIMESTAMP_NTZ). A pipeline table must opt in to this
# Delta feature, otherwise the first load fails with DELTA_FEATURES_REQUIRE_MANUAL_ENABLEMENT.
LOCAL_TIME_FEATURE: dict[str, str] = {"delta.feature.timestampNtz": "supported"}
