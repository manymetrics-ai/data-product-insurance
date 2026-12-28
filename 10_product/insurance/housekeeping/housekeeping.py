# Databricks notebook source
# MAGIC %md
# MAGIC # Housekeeping (DS-25)
# MAGIC Each run replaces every table, so no superseded rows stay in the tables. The old Delta files of earlier versions remain
# MAGIC for time travel; VACUUM deletes those older than the retention (7 days, the Delta default). Reference years older than
# MAGIC `retention_years` are removed from Silver and Gold.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "data_product_insurance")
dbutils.widgets.text("retention_years", "3")
catalog, schema = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
keep = int(dbutils.widgets.get("retention_years"))
spark.sql(f"USE {catalog}.{schema}")

# COMMAND ----------

year_tables = ["silver_sfcr_value", "fct_insurer_lob_annual", "fct_insurer_annual", "fct_market_annual", "fct_health_sector_annual"]
for t in year_tables:
    last = spark.sql(f"SELECT MAX(reference_year) AS y FROM {t}").first().y
    if last is not None:
        n = spark.sql(f"DELETE FROM {t} WHERE reference_year < {int(last) - keep + 1}").first()
        print(t, "kept years from", int(last) - keep + 1, "| deleted rows:", n[0] if n else 0)

# COMMAND ----------

tables = [r.tableName for r in spark.sql("SHOW TABLES").collect() if not r.isTemporary]
for t in tables:
    try:
        is_delta = spark.sql(f"DESCRIBE DETAIL {t}").first().format == "delta"
    except Exception:
        is_delta = False  # views, metric views included, have no files
    if is_delta:
        spark.sql(f"VACUUM {t}")
        print("vacuum", t)
