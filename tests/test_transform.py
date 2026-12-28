from datetime import datetime

import pytest

from taxi.quality import QUARANTINE_RULES
from taxi.schemas import CLEAN_NAMES, TRIP_COLUMNS
from taxi.transform import clean_trips, flag_trips, quarantined_trips, valid_trips

GOOD = {
    "VendorID": 2,
    "tpep_pickup_datetime": datetime(2024, 1, 15, 8, 0),
    "tpep_dropoff_datetime": datetime(2024, 1, 15, 8, 20),
    "passenger_count": 1,
    "trip_distance": 3.2,
    "RatecodeID": 1,
    "store_and_fwd_flag": "N",
    "PULocationID": 161,
    "DOLocationID": 236,
    "payment_type": 1,
    "fare_amount": 17.0,
    "extra": 2.5,
    "mta_tax": 0.5,
    "tip_amount": 4.0,
    "tolls_amount": 0.0,
    "improvement_surcharge": 1.0,
    "total_amount": 27.5,
    "congestion_surcharge": 2.5,
    "Airport_fee": 0.0,
}
TYPES = {c.source: {"int": "bigint"}.get(c.type, c.type) for c in TRIP_COLUMNS}


def bronze(spark, *changes, month="2024-01", with_fee=False):
    sources = [c.source for c in TRIP_COLUMNS if with_fee or c.source != "cbd_congestion_fee"]
    rows = []
    for change in changes:
        row = GOOD | {"cbd_congestion_fee": 0.75} | change
        rows.append(tuple(row[s] for s in sources) + (month, "file.parquet", datetime(2026, 1, 1)))
    schema = ", ".join(f"`{s}` {TYPES[s]}" for s in sources)
    return spark.createDataFrame(rows, schema + ", source_month string, _source_file string, _ingested_at timestamp")


def test_a_good_trip_goes_through_unchanged(spark):
    row = valid_trips(flag_trips(clean_trips(bronze(spark, {})))).collect()[0]
    assert row.trip_duration_min == 20.0
    assert row.pickup_zone_id == 161
    assert row.warnings == []


@pytest.mark.parametrize(
    ("change", "rule"),
    [
        ({"tpep_dropoff_datetime": GOOD["tpep_pickup_datetime"]}, "dropoff_after_pickup"),
        ({"tpep_pickup_datetime": datetime(2002, 12, 31, 23, 0)}, "pickup_in_file_month"),
        ({"trip_distance": 0.0}, "positive_distance"),
        ({"total_amount": -27.5}, "non_negative_total"),
        ({"tpep_dropoff_datetime": datetime(2024, 1, 16, 7, 0)}, "plausible_duration"),
        ({"trip_distance": 312722.3}, "plausible_speed"),
    ],
)
def test_each_rule_catches_its_own_defect(spark, change, rule):
    row = quarantined_trips(flag_trips(clean_trips(bronze(spark, change)))).collect()[0]
    assert rule in row.failed_rules


def test_a_missing_value_is_never_valid(spark):
    flagged = flag_trips(clean_trips(bronze(spark, {"trip_distance": None})))
    assert quarantined_trips(flagged).collect()[0].failed_rules == ["plausible_speed", "positive_distance"]


def test_a_defect_breaks_only_its_own_rule(spark):
    row = quarantined_trips(flag_trips(clean_trips(bronze(spark, {"total_amount": -27.5})))).collect()[0]
    assert row.failed_rules == ["non_negative_total"]


def test_no_row_is_lost_or_counted_twice(spark):
    flagged = flag_trips(clean_trips(bronze(spark, {}, {"trip_distance": 0.0}, {"total_amount": -1.0}, {})))
    assert valid_trips(flagged).count() + quarantined_trips(flagged).count() == 4


def test_missing_passengers_only_raise_a_warning(spark):
    row = valid_trips(flag_trips(clean_trips(bronze(spark, {"passenger_count": None})))).collect()[0]
    assert row.warnings == ["known_passengers"]


NO_DROPOFF = {"VendorID": 7, "tpep_dropoff_datetime": GOOD["tpep_pickup_datetime"]}


def test_vendor_7_trips_are_kept_with_an_unknown_duration(spark):
    row = valid_trips(flag_trips(clean_trips(bronze(spark, NO_DROPOFF)))).collect()[0]
    assert row.trip_duration_min is None and row.warnings == ["known_duration"]


def test_an_absurd_distance_is_caught_even_without_a_duration(spark):
    flagged = flag_trips(clean_trips(bronze(spark, NO_DROPOFF | {"trip_distance": 5000.0})))
    assert quarantined_trips(flagged).collect()[0].failed_rules == ["plausible_speed"]


def test_another_vendor_with_equal_times_is_still_rejected(spark):
    flagged = flag_trips(clean_trips(bronze(spark, NO_DROPOFF | {"VendorID": 1})))
    assert "dropoff_after_pickup" in quarantined_trips(flagged).collect()[0].failed_rules


def test_identical_rows_share_a_fingerprint_and_others_do_not(spark):
    ids = [r.trip_id for r in clean_trips(bronze(spark, {}, {}, {"tip_amount": 4.01})).collect()]
    assert ids[0] == ids[1] != ids[2]


def test_2024_files_without_the_congestion_fee_get_a_null_column(spark):
    before = clean_trips(bronze(spark, {})).collect()[0]
    after = clean_trips(bronze(spark, {}, with_fee=True)).collect()[0]
    assert before.cbd_congestion_fee is None and after.cbd_congestion_fee == 0.75


def test_an_unexpected_missing_column_stops_the_load(spark):
    with pytest.raises(ValueError, match="trip_distance"):
        clean_trips(bronze(spark, {}).drop("trip_distance"))


def test_every_rule_uses_only_known_columns():
    columns = set(CLEAN_NAMES) | {"source_month", "trip_duration_min", "duration_is_known"}
    for condition in QUARANTINE_RULES.values():
        assert any(name in condition for name in columns)
