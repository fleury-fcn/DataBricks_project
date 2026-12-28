"""Small helpers around Delta Lake transactions."""

from __future__ import annotations

import time


def sql_with_retry(spark, statement: str, attempts: int = 6, wait_seconds: float = 3.0):
    """Run a statement again when another commit got in first.

    Databricks compacts small files by itself just after a write. If that commit lands while RESTORE or
    UPDATE is working, Delta refuses the second commit instead of losing data. Trying again is safe: the
    refused transaction changed nothing.
    """
    for attempt in range(1, attempts + 1):
        try:
            return spark.sql(statement)
        except Exception as error:
            if "CONCURRENT" not in str(error).upper() or attempt == attempts:
                raise
            print(f"Another commit got in first, attempt {attempt + 1} of {attempts}")
            time.sleep(wait_seconds * attempt)
