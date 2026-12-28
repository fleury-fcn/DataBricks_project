from datetime import date

from taxi.zones import clean_zones, close_and_open_versions

COLUMNS = "zone_id int, borough string, zone_name string, service_zone string"


def apply(spark, day, *rows):
    spark.createDataFrame([(day, *row) for row in rows], f"effective_date date, {COLUMNS}").createOrReplaceTempView(
        "changes"
    )
    spark.sql(close_and_open_versions("zones_history", "changes"))


def versions(spark, zone_id):
    return spark.table("zones_history").where(f"zone_id = {zone_id}").orderBy("valid_from").collect()


def test_clean_zones_trims_and_can_keep_technical_columns(spark):
    raw = spark.createDataFrame(
        [("7", " Queens", "Astoria ", "Boro Zone", "f.csv")],
        "LocationID string, Borough string, Zone string, service_zone string, _source_file string",
    )
    row = clean_zones(raw, keep=("_source_file",)).collect()[0]
    assert tuple(row) == (7, "Queens", "Astoria", "Boro Zone", "f.csv")


def test_history_of_a_zone(delta):
    delta.sql("DROP TABLE IF EXISTS zones_history")
    delta.sql(f"CREATE TABLE zones_history ({COLUMNS}, valid_from date, valid_to date, is_current boolean) USING delta")
    first, second = date(2024, 1, 1), date(2024, 2, 1)
    apply(delta, first, (7, "Queens", "Astoria", "Boro Zone"), (8, "Queens", "Astoria Park", "Boro Zone"))
    apply(delta, second, (7, "Queens", "Astoria", "Yellow Zone"), (8, "Queens", "Astoria Park", "Boro Zone"))

    old, new = versions(delta, 7)
    assert (old.valid_to, old.is_current, old.service_zone) == (second, False, "Boro Zone")
    assert (new.valid_from, new.valid_to, new.is_current) == (second, None, True)
    assert len(versions(delta, 8)) == 1, "An unchanged zone must not get a new version"

    apply(delta, second, (7, "Queens", "Astoria", "Yellow Zone"))
    assert len(versions(delta, 7)) == 2, "Applying the same change twice must not create a version"
