"""Quality rules, written once and used by the notebooks, the pipeline and the tests.

Each rule is a SQL condition that a good row satisfies. A condition that evaluates to NULL counts as a
failure: an unknown value must never slip through as valid.
"""

from __future__ import annotations

# Rows that break one of these go to quarantine. Thresholds are justified in docs/quality-rules.md.
# When a vendor does not send the dropoff time, the rules about duration cannot judge the row. A limit on
# the distance replaces the limit on the speed.
QUARANTINE_RULES: dict[str, str] = {
    "dropoff_after_pickup": "NOT duration_is_known OR dropoff_at > pickup_at",
    "pickup_in_file_month": "date_format(pickup_at, 'yyyy-MM') = source_month",
    "positive_distance": "trip_distance_mi > 0",
    "non_negative_total": "total_amount >= 0",
    "plausible_duration": "NOT duration_is_known OR trip_duration_min <= 180",
    "plausible_speed": "trip_distance_mi <= CASE WHEN duration_is_known THEN 80 * trip_duration_min / 60 ELSE 100 END",
}

# Rows that break one of these are kept, and only counted.
WARNING_RULES: dict[str, str] = {
    "known_duration": "duration_is_known",
    "known_passengers": "passenger_count > 0",
    "known_zones": "pickup_zone_id BETWEEN 1 AND 263 AND dropoff_zone_id BETWEEN 1 AND 263",
}


def failed_rules_sql(rules: dict[str, str]) -> str:
    """SQL expression returning the sorted names of the rules a row breaks."""
    parts = ", ".join(f"CASE WHEN coalesce({cond}, false) THEN NULL ELSE '{name}' END" for name, cond in rules.items())
    return f"array_sort(array_compact(array({parts})))"
