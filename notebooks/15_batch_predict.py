# Databricks notebook source
# MAGIC %md
# MAGIC # Step 15 · Batch predictions
# MAGIC Applies the `champion` model to the test period and to the day that follows the last one loaded.

# COMMAND ----------

# MAGIC %pip install -q "mlflow-skinny[databricks]>=3.1,<4" "scikit-learn>=1.5,<2"

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.text("test_start", "2024-03-04")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

import mlflow
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from taxi.config import Lakehouse
from taxi.forecast import FEATURES

lake = Lakehouse(dbutils.widgets.get("catalog"))
MODEL = f"{lake.ml}.demand_forecast"
mlflow.set_registry_uri("databricks-uc")

# COMMAND ----------

# Created first, so that the dashboard always finds the table, even empty.
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {lake.ml}.predictions_zone_hour (
  pickup_zone_id INT, day DATE, hour INT, predicted_trips DOUBLE, model_version STRING, predicted_at TIMESTAMP
) CLUSTER BY (day) COMMENT 'Day-ahead forecast of trips per pickup zone and hour'
""")

# COMMAND ----------

# Training promotes a model only when it beats the simple forecasts. With little history, there may be no
# champion yet: this is a normal outcome, not a failure.
try:
    champion = MlflowClient().get_model_version_by_alias(MODEL, "champion")
except MlflowException as error:
    if error.error_code != "RESOURCE_DOES_NOT_EXIST":
        raise
    champion = None

# COMMAND ----------

if champion is None:
    dbutils.notebook.exit("No champion yet: the simple forecasts are still better. Nothing to predict.")

model = mlflow.sklearn.load_model(f"models:/{MODEL}@champion")

rows = (
    spark.table(f"{lake.ml}.features_zone_hour")
    .where(f"day >= DATE'{dbutils.widgets.get('test_start')}'")
    .select("pickup_zone_id", "day", *FEATURES)  # hour is one of the features
    .toPandas()
)
rows["predicted_trips"] = model.predict(rows[FEATURES].astype("float64"))
rows["model_version"] = str(champion.version)
spark.createDataFrame(
    rows[["pickup_zone_id", "day", "hour", "predicted_trips", "model_version"]]
).createOrReplaceTempView("new_predictions")

# COMMAND ----------

spark.sql(f"""
MERGE INTO {lake.ml}.predictions_zone_hour t USING new_predictions s
ON t.pickup_zone_id = s.pickup_zone_id AND t.day = s.day AND t.hour = s.hour
WHEN MATCHED THEN UPDATE SET predicted_trips = s.predicted_trips, model_version = s.model_version,
                             predicted_at = current_timestamp()
WHEN NOT MATCHED THEN INSERT (pickup_zone_id, day, hour, predicted_trips, model_version, predicted_at)
  VALUES (s.pickup_zone_id, s.day, s.hour, s.predicted_trips, s.model_version, current_timestamp())
""")

# COMMAND ----------

display(
    spark.sql(f"""
SELECT p.day, sum(p.predicted_trips) AS predicted, sum(f.trips) AS observed
FROM {lake.ml}.predictions_zone_hour p
JOIN {lake.ml}.features_zone_hour f USING (pickup_zone_id, day, hour)
GROUP BY p.day ORDER BY p.day
""")
)
