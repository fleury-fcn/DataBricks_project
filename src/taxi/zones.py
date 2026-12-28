"""Zone dimension: cleaning, reference list and hand-written history (slowly changing dimension, type 2)."""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

TRACKED = ("borough", "zone_name", "service_zone")


def clean_zones(raw: DataFrame, keep: tuple[str, ...] = ()) -> DataFrame:
    """Rename and trim the lookup. `keep` lists the technical columns to carry along."""
    return raw.select(
        F.col("LocationID").cast("int").alias("zone_id"),
        F.trim("Borough").alias("borough"),
        F.trim("Zone").alias("zone_name"),
        F.trim("service_zone").alias("service_zone"),
        *keep,
    )


def close_and_open_versions(target: str, changes: str) -> str:
    """MERGE that closes the current version of a changed zone and opens a new one.

    Each changed zone appears twice in the source: once with its key, to close the old version, and once
    with a null key, which can never match and is therefore inserted as the new version.
    """

    def differs(source: str) -> str:
        return " OR ".join(f"{source}.{col} IS DISTINCT FROM t.{col}" for col in TRACKED)

    columns = ", ".join(("zone_id", *TRACKED))
    values = ", ".join(f"s.{col}" for col in ("zone_id", *TRACKED))
    return f"""
MERGE INTO {target} AS t
USING (
  SELECT c.zone_id AS merge_key, c.* FROM {changes} AS c
  UNION ALL
  SELECT NULL AS merge_key, c.* FROM {changes} AS c
  JOIN {target} AS t ON t.zone_id = c.zone_id AND t.is_current AND ({differs("c")})
) AS s
ON t.zone_id = s.merge_key AND t.is_current
WHEN MATCHED AND ({differs("s")}) THEN
  UPDATE SET is_current = false, valid_to = s.effective_date
WHEN NOT MATCHED THEN
  INSERT ({columns}, valid_from, valid_to, is_current)
  VALUES ({values}, s.effective_date, NULL, true)"""
