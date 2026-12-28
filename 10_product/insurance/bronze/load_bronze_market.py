# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: market sources (DS-10)
# MAGIC - `bronze_dgsfp_insurer`: every Spanish insurer and year, DGSFP book of accounts (non-life technical account, all lines together, and S.23.01 solvency), thousand EUR.
# MAGIC - `bronze_eiopa_pce`: Spain, non-life, S.05.01 items from EIOPA insurance statistics (solo, annual), EUR million.
# MAGIC The checks in `../ingest/market_checks.py` run first; failed rows go to `quarantine_dgsfp_insurer` and `quarantine_eiopa_pce`.
# MAGIC Housekeeping: each run replaces all four tables.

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

ingest_dir = os.path.normpath(os.path.join(os.getcwd(), "..", "ingest"))
sys.path.insert(0, ingest_dir)
import market_checks as mc  # noqa: E402


def write(rows, status, name, numeric):
    pdf = pd.DataFrame(rows)
    pdf["check_status"] = status
    for c in numeric:
        pdf[c] = pd.to_numeric(pdf[c], errors="coerce")
    pdf = pdf.astype(object).where(pd.notnull(pdf), None)  # empty cells become NULL, not NaN
    df = spark.createDataFrame(pdf).withColumn("load_ts", F.current_timestamp())
    df.filter(~F.col("check_status").startswith("failed")).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalog}.{schema}.bronze_{name}")
    df.filter(F.col("check_status").startswith("failed")).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalog}.{schema}.quarantine_{name}")
    return df.groupBy("check_status").count()


dg = mc.load(os.path.join(ingest_dir, "dgsfp_insurers.csv"))
display(write(dg, mc.check_dgsfp(dg), "dgsfp_insurer",
              ["year", "nl_direct_premiums_written", "nl_premiums_earned_net", "nl_claims_net", "nl_operating_expenses_net",
               "nl_other_technical_expenses", "nl_other_technical_income", "eligible_own_funds_scr", "scr", "mcr", "solvency_ratio"]))

ei = mc.load(os.path.join(ingest_dir, "eiopa_es_nonlife_pce.csv"))
display(write(ei, mc.check_eiopa(ei), "eiopa_pce", ["reference_year", "value_meur", "submissions"]))
