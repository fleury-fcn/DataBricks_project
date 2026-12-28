"""Gold: star schema and indicators, refreshed incrementally by Databricks when it can."""

import sys

sys.path.append(spark.conf.get("taxi.src_path"))

from pyspark import pipelines as dp

from taxi import gold
from taxi.config import Lakehouse
from taxi.schemas import LOCAL_TIME_FEATURE

lake = Lakehouse(spark.conf.get("taxi.catalog"))
g, silver = lake.gold, lake.silver
current_zones = f"(SELECT * FROM {silver}.zones_history WHERE __END_AT IS NULL)"

VIEWS = {
    "dim_zone": (gold.dim_zone(current_zones, f"{lake.bronze}.congestion_zones"), ["zone_id"], "Taxi zones"),
    "dim_date": (gold.dim_date(f"{silver}.trips"), ["date_key"], "Calendar of the months loaded"),
    "dim_payment": (gold.dim_payment(), ["payment_type_id"], "How the passenger paid"),
    "fact_trips": (
        gold.fact_trips(f"{silver}.trips", f"{g}.dim_zone"),
        ["pickup_date", "pickup_zone_id"],
        "One row per valid trip",
    ),
    "kpi_daily": (gold.kpi_daily(f"{g}.fact_trips"), ["pickup_date"], "Daily indicators"),
    "demand_zone_hour": (
        gold.demand_zone_hour(f"{g}.fact_trips"),
        ["pickup_date", "pickup_zone_id"],
        "Trips per pickup zone and hour; hours without any trip are absent",
    ),
    "congestion_impact": (
        gold.congestion_impact(f"{g}.fact_trips"),
        ["year"],
        "Each month compared with the same month one year before, inside and outside the congestion zone",
    ),
    "quality_by_month": (
        gold.quality_by_month(f"{lake.bronze}.trips_raw", f"{silver}.trips_quarantine"),
        ["rule"],
        "Rejected rows per month and per rule. A row that breaks two rules is counted twice",
    ),
}


def declare(name: str, query: str, cluster_by: list[str], comment: str) -> None:
    @dp.materialized_view(
        name=f"{g}.{name}",
        comment=comment,
        cluster_by=cluster_by,
        table_properties={"quality": "gold"} | LOCAL_TIME_FEATURE,
    )
    def view():
        return spark.sql(query)


for name, (query, cluster_by, comment) in VIEWS.items():
    declare(name, query, cluster_by, comment)
