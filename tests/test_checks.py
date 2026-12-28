import pytest

from taxi.checks import monthly_checks
from taxi.config import Lakehouse

LAKE = Lakehouse("spark_catalog")


@pytest.fixture
def build(spark):
    """Create a tiny but complete lakehouse: 10 source rows, 9 valid, 1 rejected."""

    def _build(min_vendor_rows=1, **changes):
        n = {"source": 10, "bronze": 10, "rescued": 0, "silver": 9, "ids": 9, "quarantine": 1, "fact": 9, "daily": 9}
        n |= {"rejected_vendor": 1} | changes
        for db in ("ops", "bronze", "silver", "gold"):
            spark.sql(f"DROP DATABASE IF EXISTS {db} CASCADE")
            spark.sql(f"CREATE DATABASE {db}")

        def table(name, select):
            spark.sql(f"CREATE TABLE {name} USING parquet AS {select}")

        month = "'2024-01' AS source_month"
        table(
            "ops.ingestion_audit",
            f"SELECT 'trips' AS dataset, {month}, 'downloaded' AS status, {n['source']}L AS row_count",
        )
        table(
            "bronze.trips_raw",
            f"SELECT {month}, CASE WHEN id < {n['rescued']} THEN 'x' END AS _rescued_data FROM range({n['bronze']})",
        )
        table(
            "silver.trips",
            f"SELECT {month}, 1 AS vendor_id, id % {n['ids']} AS trip_id, 10D AS total_amount "
            f"FROM range({n['silver']})",
        )
        table(
            "silver.trips_quarantine",
            f"SELECT {month}, {n['rejected_vendor']} AS vendor_id FROM range({n['quarantine']})",
        )
        table("gold.fact_trips", f"SELECT {month}, 10D AS total_amount FROM range({n['fact']})")
        table("gold.kpi_daily", f"SELECT DATE'2024-01-01' AS pickup_date, {n['daily']}L AS trips")
        return {
            r.check_name
            for r in spark.sql(monthly_checks(LAKE, min_vendor_rows=min_vendor_rows)).collect()
            if not r.passed
        }

    return _build


def test_a_healthy_lakehouse_passes_every_check(build):
    assert build(quarantine=1) == set()


@pytest.mark.parametrize(
    ("defect", "expected"),
    [
        ({"bronze": 9, "quarantine": 0}, {"bronze_equals_source_file"}),
        ({"rescued": 1}, {"nothing_rescued"}),
        ({"ids": 8}, {"silver_ids_are_unique"}),
        ({"quarantine": 2}, {"silver_plus_quarantine_within_bronze", "quarantine_share_is_usual"}),
        ({"fact": 8, "daily": 8}, {"fact_equals_silver", "fact_revenue_equals_silver"}),
        ({"daily": 5}, {"daily_kpi_equals_fact"}),
        ({"rejected_vendor": 7}, {"no_vendor_mostly_rejected"}),
    ],
)
def test_each_defect_is_caught_by_the_right_check(build, defect, expected):
    assert build(**defect) == expected


def test_a_tiny_vendor_does_not_raise_the_alarm(build):
    assert build(min_vendor_rows=2, rejected_vendor=7) == set()
