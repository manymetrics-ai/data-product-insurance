# Databricks notebook source
# MAGIC %md
# MAGIC # Metric views (DS-13)
# MAGIC Each `metric_*.yaml` in this folder is a Unity Catalog metric view (YAML 1.1). `${catalog}` and `${schema}` are replaced,
# MAGIC then the view is created with CREATE OR REPLACE VIEW ... WITH METRICS LANGUAGE YAML. Same method as the employability product (copied, not shared).

# COMMAND ----------

import glob
import os

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "data_product_insurance")
catalog, schema = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
files = sorted(glob.glob(os.path.join(os.getcwd(), "metric_*.yaml")))
if not files:
    raise RuntimeError("No metric view definitions found")
for path in files:
    name = os.path.splitext(os.path.basename(path))[0]
    body = open(path, encoding="utf-8").read().replace("${catalog}", catalog).replace("${schema}", schema)
    if "$$" in body:
        raise RuntimeError(f"{name}: the definition cannot contain $$")
    spark.sql(f"CREATE OR REPLACE VIEW {catalog}.{schema}.{name} WITH METRICS LANGUAGE YAML AS $$\n{body}\n$$")
    print("created", name)
