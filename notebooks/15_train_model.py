# Databricks notebook source
# MAGIC %md
# MAGIC # Step 15 · Train the demand forecast
# MAGIC Predicts the trips of each zone and hour, one day ahead. The model must beat two simple forecasts on
# MAGIC days it has never seen. Otherwise it is recorded, but not promoted.

# COMMAND ----------

# MAGIC %pip install -q "mlflow-skinny[databricks]>=3.1,<4" "scikit-learn>=1.5,<2"

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.text("test_start", "2024-03-04")
dbutils.widgets.text("test_end", "2024-03-31")
dbutils.widgets.text("experiment_id", "")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from datetime import datetime

import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.models import infer_signature
from pyspark.sql import functions as F
from sklearn.ensemble import HistGradientBoostingRegressor

from taxi.config import Lakehouse
from taxi.forecast import FEATURES, TARGET, busiest_zones_sql, features_sql, scores, test_period

lake = Lakehouse(dbutils.widgets.get("catalog"))
MODEL = f"{lake.ml}.demand_forecast"

# COMMAND ----------

demand = f"{lake.gold}.demand_zone_hour"
last_day = spark.table(demand).agg(F.max("pickup_date")).first()[0]
test_start, test_end = test_period(last_day, dbutils.widgets.get("test_start"), dbutils.widgets.get("test_end"))
dbutils.jobs.taskValues.set("test_start", test_start)  # the next task predicts from this day on
spark.sql(f"CREATE OR REPLACE TABLE {lake.ml}.forecast_zones AS {busiest_zones_sql(demand, test_start)}")
spark.sql(f"""
CREATE OR REPLACE TABLE {lake.ml}.features_zone_hour CLUSTER BY (day)
COMMENT 'Features known the day before. A null target marks the day to forecast' AS
{features_sql(demand, f"{lake.ml}.forecast_zones")}
""")

data = spark.table(f"{lake.ml}.features_zone_hour").where("trips IS NOT NULL").toPandas()
data["day"] = pd.to_datetime(data["day"])
data[FEATURES + [TARGET]] = data[FEATURES + [TARGET]].astype("float64")
train = data[data["day"] < test_start]
test = data[(data["day"] >= test_start) & (data["day"] <= test_end)]
print(f"Train: {len(train):,} rows to {train['day'].max():%Y-%m-%d}. Test: {len(test):,} rows from {test_start}")
assert len(train) and len(test), "Not enough history for this test period"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Reference forecasts
# MAGIC A model is only useful if it does better than what anyone could compute in one line.

# COMMAND ----------

baselines = {
    "same_hour_last_week": scores(test[TARGET], test["trips_7d_before"]),
    "mean_of_4_weeks": scores(test[TARGET], test["mean_4_weeks"]),
}
print(baselines)

# COMMAND ----------

mlflow.set_registry_uri("databricks-uc")
if dbutils.widgets.get("experiment_id"):
    mlflow.set_experiment(experiment_id=dbutils.widgets.get("experiment_id"))

params = {"loss": "poisson", "learning_rate": 0.08, "max_iter": 400, "max_leaf_nodes": 63, "min_samples_leaf": 50}
client = MlflowClient()

with mlflow.start_run(run_name=f"demand-{test_start}") as run:
    model = HistGradientBoostingRegressor(
        **params, categorical_features=["zone_rank"], early_stopping=True, validation_fraction=0.1, random_state=42
    )
    model.fit(train[FEATURES], train[TARGET])
    predicted = model.predict(test[FEATURES])
    result = scores(test[TARGET], predicted)

    mlflow.log_params(params | {"train_rows": len(train), "test_start": test_start, "test_end": test_end})
    mlflow.log_metrics({f"test_{k}": v for k, v in result.items()})
    for name, values in baselines.items():
        mlflow.log_metrics({f"{name}_{k}": v for k, v in values.items()})
    info = mlflow.sklearn.log_model(
        model,
        name="model",
        signature=infer_signature(train[FEATURES], predicted),
        input_example=train[FEATURES].head(3),
        registered_model_name=MODEL,
    )
version = info.registered_model_version
print("Model:", result)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Promotion
# MAGIC The `champion` alias moves only when the new version beats the reference forecasts. The prediction
# MAGIC job always asks for `champion` and never for a version number.

# COMMAND ----------

best_baseline = min(v["wape"] for v in baselines.values())
promoted = result["wape"] < best_baseline
if promoted:
    client.set_registered_model_alias(MODEL, "champion", version)
client.set_model_version_tag(MODEL, version, "beats_baselines", str(promoted).lower())

summary = [("model", version, *result.values())] + [(n, None, *v.values()) for n, v in baselines.items()]
report = spark.createDataFrame(
    [(test_start, test_end, n, str(v) if v else None, m, w) for n, v, m, w in summary],
    "test_start STRING, test_end STRING, forecast STRING, model_version STRING, mae DOUBLE, wape DOUBLE",
)
report = report.withColumn("scored_at", F.lit(datetime.now()))
report.write.mode("append").saveAsTable(f"{lake.ml}.forecast_scores")
display(report)
print(f"Version {version} {'promoted' if promoted else 'kept aside'}: WAPE {result['wape']:.1%} vs {best_baseline:.1%}")
