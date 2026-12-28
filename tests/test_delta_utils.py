import pytest

from taxi.delta_utils import sql_with_retry


class FakeSpark:
    def __init__(self, *errors):
        self.errors, self.calls = list(errors), 0

    def sql(self, _):
        self.calls += 1
        if self.errors:
            raise RuntimeError(self.errors.pop(0))
        return "done"


def test_a_conflict_is_retried():
    spark = FakeSpark("[DELTA_CONCURRENT_WRITE] ...", "[DELTA_CONCURRENT_WRITE] ...")
    assert sql_with_retry(spark, "RESTORE", wait_seconds=0) == "done" and spark.calls == 3


def test_any_other_error_is_raised_at_once():
    spark = FakeSpark("TABLE_NOT_FOUND")
    with pytest.raises(RuntimeError, match="TABLE_NOT_FOUND"):
        sql_with_retry(spark, "RESTORE", wait_seconds=0)
    assert spark.calls == 1


def test_it_gives_up_after_the_last_attempt():
    with pytest.raises(RuntimeError, match="CONCURRENT"):
        sql_with_retry(FakeSpark(*["CONCURRENT"] * 9), "RESTORE", attempts=3, wait_seconds=0)
