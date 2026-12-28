from datetime import date, timedelta

import pytest

from taxi import forecast
from taxi.forecast import FEATURES, busiest_zones_sql, features_sql, scores

START = date(2024, 1, 1)


@pytest.fixture(scope="module")
def features(spark):
    """40 days. Zone 1 has as many trips at 9 as the day number, zone 2 one single trip on the last day."""
    rows = [(1, START + timedelta(days=i), 9, i + 1) for i in range(40)] + [(2, START + timedelta(days=39), 9, 500)]
    spark.createDataFrame(
        rows, "pickup_zone_id int, pickup_date date, pickup_hour int, trips int"
    ).createOrReplaceTempView("demand")
    spark.sql(busiest_zones_sql("demand", "2024-02-01")).createOrReplaceTempView("ranked_zones")
    return spark.sql(features_sql("demand", "ranked_zones"))


def test_zones_are_chosen_without_looking_at_the_test_period(features, spark):
    assert [r.pickup_zone_id for r in spark.table("ranked_zones").collect()] == [1]


def test_lags_point_to_the_right_days(features):
    row = features.where("day = DATE'2024-01-31' AND hour = 9").collect()[0]
    assert row.trips == 31
    assert (row.trips_1d_before, row.trips_7d_before, row.trips_28d_before) == (30, 24, 3)
    assert row.mean_4_weeks == (24 + 17 + 10 + 3) / 4


def test_rows_without_a_full_past_are_dropped(features):
    assert features.agg({"day": "min"}).first()[0] == START + timedelta(days=28)


def test_empty_hours_count_as_zero(features):
    assert features.where("day = DATE'2024-01-31' AND hour = 3").collect()[0].trips == 0


def test_the_next_day_is_ready_to_forecast(features):
    rows = features.where("trips IS NULL").collect()
    assert len(rows) == 24 and {r.day for r in rows} == {START + timedelta(days=40)}


def test_every_feature_exists(features):
    assert set(FEATURES) <= set(features.columns)


def test_scores():
    assert scores([10, 0, 10], [8, 0, 14]) == {"mae": 2.0, "wape": pytest.approx(0.3)}


def test_the_selection_used_for_predictions_has_no_duplicate_column():
    columns = ["pickup_zone_id", "day", *FEATURES]
    assert len(columns) == len(set(columns)) and "hour" in columns


def test_automatic_period_is_the_last_two_months():
    # Called through the module: pytest would collect a function named test_* as a test.
    assert forecast.test_period(date(2026, 10, 31)) == ("2026-09-01", "2026-10-31")
    assert forecast.test_period(date(2027, 1, 31)) == ("2026-12-01", "2027-01-31")


def test_a_period_given_by_hand_is_respected():
    assert forecast.test_period(date(2025, 1, 31), "2024-03-04", "2024-03-31") == ("2024-03-04", "2024-03-31")
