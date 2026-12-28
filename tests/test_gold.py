from datetime import date, datetime

import pytest

from taxi import gold


@pytest.fixture(scope="module")
def tables(spark):
    spark.createDataFrame(
        [
            (161, "Manhattan", "Midtown Center", "Yellow Zone"),
            (132, "Queens", "JFK Airport", "Airports"),
            (7, "Queens", "Astoria", "Boro Zone"),
            (264, "Unknown", "N/A", "N/A"),
        ],
        "zone_id int, borough string, zone_name string, service_zone string",
    ).createOrReplaceTempView("zones")
    spark.createDataFrame([(161,)], "zone_id int").createOrReplaceTempView("cbd")
    spark.sql(gold.dim_zone("zones", "cbd")).createOrReplaceTempView("dim_zone")

    def trip(i, at, pu, do, minutes=30.0, miles=5.0, total=20.0, pay=1):
        return (i, f"{at:%Y-%m}", at, pu, do, pay, 1, miles, minutes, 15.0, 3.0, 0.0, 2.5, 0.0, None, total)

    spark.createDataFrame(
        [
            trip(1, datetime(2024, 1, 2, 9), 161, 7),  # before the 5th: ignored by congestion_impact
            trip(2, datetime(2024, 1, 10, 9), 161, 7),
            trip(3, datetime(2024, 1, 10, 9), 161, 132, pay=2),
            trip(4, datetime(2024, 1, 11, 23), 7, 132),
            trip(5, datetime(2025, 1, 10, 9), 7, 161, minutes=15.0),
            trip(6, datetime(2025, 1, 10, 10), 999, 7),  # zone that does not exist
        ],
        "trip_id bigint, source_month string, pickup_at timestamp_ntz, pickup_zone_id int, dropoff_zone_id int, "
        "payment_type_id int, passenger_count int, trip_distance_mi double, trip_duration_min double, "
        "fare_amount double, tip_amount double, tolls_amount double, congestion_surcharge double, "
        "airport_fee double, cbd_congestion_fee double, total_amount double",
    ).createOrReplaceTempView("trips")
    spark.sql(gold.fact_trips("trips", "dim_zone")).createOrReplaceTempView("fact")
    return spark


def test_the_fact_table_keeps_every_trip(tables):
    assert tables.table("fact").count() == tables.table("trips").count()


def test_unknown_zones_are_attached_to_the_unknown_member(tables):
    row = tables.table("fact").where("trip_id = 6").collect()[0]
    assert row.pickup_zone_id == gold.UNKNOWN_ZONE and row.touches_congestion_zone is False


def test_a_trip_touches_the_zone_by_pickup_or_dropoff(tables):
    touching = {r.trip_id for r in tables.table("fact").where("touches_congestion_zone").collect()}
    assert touching == {1, 2, 3, 5}


def test_speed_is_miles_per_hour(tables):
    assert tables.table("fact").where("trip_id = 2").collect()[0].average_speed_mph == 10.0


def test_tip_rate_uses_card_trips_only(tables):
    row = tables.sql(gold.kpi_daily("fact")).where("pickup_date = DATE'2024-01-10'").collect()[0]
    assert row.trips == 2 and row.card_tip_rate == pytest.approx(3.0 / 15.0)


def test_calendar_covers_whole_months_and_marks_the_start_of_the_charge(tables):
    days = {r.date_key: r for r in tables.sql(gold.dim_date("trips")).collect()}
    assert min(days) == date(2024, 1, 1) and max(days) == date(2025, 1, 31)
    assert not days[date(2025, 1, 4)].is_congestion_pricing and days[date(2025, 1, 5)].is_congestion_pricing
    assert days[date(2024, 1, 6)].is_weekend and days[date(2024, 1, 6)].iso_weekday == 6


def test_congestion_impact_compares_the_same_month_one_year_apart(tables):
    rows = {r.touches_congestion_zone: r for r in tables.sql(gold.congestion_impact("fact")).collect()}
    # Two trips on 10 January 2024, one on 10 January 2025. The trip of 2 January 2024 is out.
    assert rows[True].trips_per_day_year_before == 2 and rows[True].trips_change == -0.5
    assert rows[True].speed_change == pytest.approx(1.0)


def test_payment_labels_have_unique_keys(tables):
    rows = tables.sql(gold.dim_payment()).collect()
    assert len({r.payment_type_id for r in rows}) == len(rows) == 7
