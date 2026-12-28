from datetime import date

import pytest

from taxi.config import Lakehouse, month_range, parse_months


def test_month_range_crosses_a_year():
    assert month_range("2024-11", "2025-02") == ["2024-11", "2024-12", "2025-01", "2025-02"]


def test_full_history_is_34_months():
    assert len(month_range("2024-01", "2026-10")) == 34


def test_parse_months_mixes_ranges_and_lists_without_duplicates():
    assert parse_months("2024-01:2024-03, 2024-02, 2025-01") == ["2024-01", "2024-02", "2024-03", "2025-01"]


def test_now_follows_the_calendar():
    assert parse_months("2024-01:now", date(2024, 3, 5)) == ["2024-01", "2024-02", "2024-03"]
    assert parse_months("2026-10:now", date(2027, 1, 5))[-1] == "2027-01"


@pytest.mark.parametrize("bad", ["", "2024-13", "2024-1", "january", "2024-03:2024-01"])
def test_parse_months_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_months(bad)


def test_lab_layers_never_share_a_schema_with_the_pipeline():
    lab, main = Lakehouse("taxi_dev", lab=True), Lakehouse("taxi_dev")
    assert {lab.bronze, lab.silver, lab.gold}.isdisjoint({main.bronze, main.silver, main.gold})


def test_catalog_name_is_checked_before_it_reaches_sql():
    with pytest.raises(ValueError):
        Lakehouse("taxi; DROP SCHEMA gold")
