# Databricks notebook source
# MAGIC %md
# MAGIC # Step 13 · Who may see what
# MAGIC Rights go to groups, never to people. Analysts read Gold and nothing else; engineers work on every
# MAGIC layer. The groups are created once with `scripts/create_groups.py`.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.dropdown("with_lab", "true", ["true", "false"])
dbutils.widgets.text("deployer", "")

# COMMAND ----------

import os
import sys

sys.path.append(os.path.abspath("../src"))

from taxi.config import Lakehouse

lake = Lakehouse(dbutils.widgets.get("catalog"))
ANALYSTS, ENGINEERS = "taxi_analysts", "taxi_engineers"

# COMMAND ----------

for statement in (
    f"GRANT USE CATALOG ON CATALOG {lake.catalog} TO `{ANALYSTS}`",
    f"GRANT USE SCHEMA, SELECT ON SCHEMA {lake.gold} TO `{ANALYSTS}`",
    f"GRANT USE CATALOG, USE SCHEMA, SELECT, MODIFY, CREATE TABLE ON CATALOG {lake.catalog} TO `{ENGINEERS}`",
    f"GRANT READ VOLUME, WRITE VOLUME ON VOLUME {lake.catalog}.landing.raw_files TO `{ENGINEERS}`",
    f"ALTER SCHEMA {lake.gold} SET TAGS ('domain' = 'mobility', 'layer' = 'gold')",
):
    spark.sql(statement)

# COMMAND ----------

# MAGIC %md
# MAGIC ## The identity that deploys from GitHub
# MAGIC The alert and the Genie space check that their author can read Gold. It gets that, and no right to write.

# COMMAND ----------

deployer = dbutils.widgets.get("deployer")
if deployer:
    spark.sql(f"GRANT USE CATALOG ON CATALOG {lake.catalog} TO `{deployer}`")
    spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {lake.gold} TO `{deployer}`")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Proof: what can an analyst read?

# COMMAND ----------

readable = spark.sql(f"""
SELECT schema_name FROM {lake.catalog}.information_schema.schema_privileges
WHERE grantee = '{ANALYSTS}' AND privilege_type = 'SELECT'
""")
display(readable)
assert {r.schema_name for r in readable.collect()} == {"gold"}, "Analysts must read Gold and nothing else"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Row filter and column mask, on a copy
# MAGIC The rules live in the catalog and apply to every tool: notebook, dashboard, Power BI. They are shown
# MAGIC on a lab table, because the real tables hold no personal data and need no such rule.

# COMMAND ----------

if dbutils.widgets.get("with_lab") == "true":
    demo = f"{lake.catalog}.lab_gold.kpi_by_borough_protected"
    functions = f"{lake.catalog}.lab_gold"
    spark.sql(f"""
    CREATE OR REPLACE TABLE {demo} AS
    SELECT z.borough, count(*) AS trips, round(sum(f.tip_amount), 2) AS tips_usd
    FROM {lake.gold}.fact_trips f JOIN {lake.gold}.dim_zone z ON z.zone_id = f.pickup_zone_id GROUP BY z.borough
    """)
    before = spark.table(demo)
    display(before)
    total = before.count()

    spark.sql(f"""
    CREATE OR REPLACE FUNCTION {functions}.only_manhattan_for_others(borough STRING) RETURNS BOOLEAN
    RETURN is_account_group_member('{ENGINEERS}') OR borough = 'Manhattan'
    """)
    spark.sql(f"""
    CREATE OR REPLACE FUNCTION {functions}.hide_tips_from_others(tips_usd DOUBLE) RETURNS DOUBLE
    RETURN CASE WHEN is_account_group_member('{ENGINEERS}') THEN tips_usd END
    """)
    spark.sql(f"ALTER TABLE {demo} SET ROW FILTER {functions}.only_manhattan_for_others ON (borough)")
    spark.sql(f"ALTER TABLE {demo} ALTER COLUMN tips_usd SET MASK {functions}.hide_tips_from_others")

    after = spark.table(demo).collect()
    display(spark.table(demo))
    is_engineer = spark.sql(f"SELECT is_account_group_member('{ENGINEERS}')").first()[0]
    if is_engineer:
        assert len(after) == total
        print("You are an engineer: you see every row and every value")
    else:
        assert [r.borough for r in after] == ["Manhattan"] and after[0].tips_usd is None
        print(f"You are not in {ENGINEERS}: 1 row out of {total}, and the tips are hidden")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Lineage and cost, read from the system tables
# MAGIC These tables need a right that only an account administrator can give. Without it, the cells say so
# MAGIC and the notebook goes on.

# COMMAND ----------

QUERIES = {
    "Where does fact_trips come from?": f"""
        SELECT DISTINCT source_table_full_name FROM system.access.table_lineage
        WHERE target_table_full_name = '{lake.gold}.fact_trips' AND source_table_full_name IS NOT NULL""",
    "What did the project consume, by product?": """
        SELECT u.usage_date, u.billing_origin_product AS product, round(sum(u.usage_quantity), 2) AS dbu,
               round(sum(u.usage_quantity * p.pricing.default), 2) AS list_price, first(p.currency_code) AS currency
        FROM system.billing.usage u
        LEFT JOIN system.billing.list_prices p ON p.sku_name = u.sku_name AND p.cloud = u.cloud
          AND u.usage_start_time >= p.price_start_time
          AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
        WHERE u.usage_date >= current_date() - 30
        GROUP BY ALL ORDER BY u.usage_date DESC, dbu DESC""",
}
for title, query in QUERIES.items():
    print(title)
    try:
        display(spark.sql(query))
    except Exception as error:
        print("  not readable:", str(error).splitlines()[0][:200])
