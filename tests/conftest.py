import os

import pytest

# The Delta Lake jars come from Maven. They are available in GitHub Actions, not on every laptop, so the
# tests that need MERGE run only when this variable is set.
WITH_DELTA = os.environ.get("TAXI_TEST_DELTA") == "1"


@pytest.fixture(scope="session")
def spark(tmp_path_factory):
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder.master("local[2]")
        .appName("taxi-tests")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.warehouse.dir", str(tmp_path_factory.mktemp("warehouse")))
        .config("spark.ui.enabled", "false")
        # Same behaviour as Databricks serverless, where ANSI mode is the default.
        .config("spark.sql.ansi.enabled", "true")
    )
    if WITH_DELTA:
        from delta import configure_spark_with_delta_pip

        builder = configure_spark_with_delta_pip(
            builder.config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension").config(
                "spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"
            )
        )
    session = builder.getOrCreate()
    yield session
    session.stop()


@pytest.fixture
def delta(spark):
    if not WITH_DELTA:
        pytest.skip("Needs Delta Lake: set TAXI_TEST_DELTA=1")
    return spark
