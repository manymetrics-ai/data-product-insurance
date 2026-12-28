# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: figures extracted from SFCR reports (DS-9)
# MAGIC One row per figure as printed in the public Solvency and Financial Condition Reports,
# MAGIC with its source (URL and page), extraction method and validation status.
# MAGIC The checks in `../ingest/checks.py` run first; cells that fail go to `quarantine_sfcr_cell`.
# MAGIC Housekeeping: each run replaces both tables, so only the current extraction is kept.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "data_product_insurance")
catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")

# COMMAND ----------

import os
import sys

import pandas as pd
from pyspark.sql import functions as F

here = os.getcwd()  # serverless notebooks run in their own workspace folder
ingest_dir = os.path.normpath(os.path.join(here, "..", "ingest"))
sys.path.insert(0, ingest_dir)
import checks  # noqa: E402

csv_path = os.path.join(ingest_dir, "sfcr_cells.csv")
rows = checks.load(csv_path)
status = checks.run(rows)
for r, s in zip(rows, status):
    r["validation_status"] = s

pdf = pd.DataFrame(rows)
pdf["value"] = pdf["value"].astype(float)
pdf["reference_year"] = pdf["reference_year"].astype(int)
pdf["source_report_year"] = pdf["source_report_year"].astype(int)
df = spark.createDataFrame(pdf.astype({"page": str})).withColumn("load_ts", F.current_timestamp())

ok = df.filter(~F.col("validation_status").startswith("failed"))
bad = df.filter(F.col("validation_status").startswith("failed"))

ok.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalog}.{schema}.bronze_sfcr_cell")
bad.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalog}.{schema}.quarantine_sfcr_cell")

summary = df.groupBy("entity", "validation_status").count().orderBy("entity", "validation_status")
display(summary)
