# Databricks notebook source
# MAGIC %md
# MAGIC # Silver and Gold (DS-11 to DS-13)
# MAGIC Silver: one row per figure with official codes, numeric values and the original preferred over the comparative.
# MAGIC Gold: the indicators of the benchmark. Rules (owner decision, 28/12/2026):
# MAGIC - Combined ratio by line = (net claims + expenses incurred of the line, R0550) / net earned premiums.
# MAGIC - Combined ratio of the total = (net claims + total expenses, R1300) / net earned premiums; if R1300 is missing or quarantined, R0550 + R1210.
# MAGIC - Committee cards: DGSFP accounting measure for growth and market; S.05.01 for the detail by line.
# MAGIC - Line 7 is "Fire and other damage to property", never "home".
# MAGIC Housekeeping: every run replaces all tables.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "data_product_insurance")
c, s = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
spark.sql(f"USE {c}.{s}")

# COMMAND ----------

import os
import pandas as pd
ref = os.path.normpath(os.path.join(os.getcwd(), "..", "reference"))
for name, f in (("dim_line_of_business", "line_of_business.csv"), ("dim_insurer", "insurer.csv")):
    spark.createDataFrame(pd.read_csv(os.path.join(ref, f), dtype=str).fillna("")).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE silver_sfcr_value AS
WITH v AS (
  SELECT dgsfp_key, entity, template, row_code, row_label, column_code, CAST(reference_year AS INT) AS reference_year,
         CAST(source_report_year AS INT) AS source_report_year, figure_type, CAST(value AS DOUBLE) AS value, unit, page, source_url,
         extraction_method, validation_status, reviewed_note
  FROM bronze_sfcr_cell),
r AS (
  SELECT *, MIN(value) OVER (PARTITION BY dgsfp_key, template, row_code, column_code, reference_year)
          <> MAX(value) OVER (PARTITION BY dgsfp_key, template, row_code, column_code, reference_year) AS restated,
         ROW_NUMBER() OVER (PARTITION BY dgsfp_key, template, row_code, column_code, reference_year
                            ORDER BY CASE figure_type WHEN 'original' THEN 0 ELSE 1 END, source_report_year DESC) AS rn
  FROM v)
SELECT r.dgsfp_key, r.entity, r.template, r.row_code, r.row_label, r.column_code, r.reference_year, r.source_report_year, r.figure_type,
       r.value, r.unit, r.page, r.source_url, r.extraction_method, r.validation_status, r.reviewed_note, r.restated,
       l.lob_code, l.family AS lob_family
FROM r LEFT JOIN dim_line_of_business l ON r.template = 'S.05.01' AND r.column_code = l.s0501_column
WHERE rn = 1
""")

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE fct_insurer_lob_annual AS
WITH p AS (
  SELECT dgsfp_key, reference_year, lob_code, lob_family,
    MAX(CASE WHEN row_code = 'R0110' THEN value END) AS gross_direct_premiums_written,
    MAX(CASE WHEN row_code = 'R0200' THEN value END) AS net_premiums_written,
    MAX(CASE WHEN row_code = 'R0300' THEN value END) AS net_premiums_earned,
    MAX(CASE WHEN row_code = 'R0400' THEN value END) AS net_claims_incurred,
    MAX(CASE WHEN row_code = 'R0550' THEN value END) AS expenses_incurred
  FROM silver_sfcr_value WHERE template = 'S.05.01' AND lob_code IS NOT NULL
  GROUP BY ALL)
SELECT p.*,
  (net_claims_incurred + expenses_incurred) / NULLIF(net_premiums_earned, 0) AS combined_ratio_net,
  gross_direct_premiums_written / NULLIF(LAG(gross_direct_premiums_written) OVER (PARTITION BY dgsfp_key, lob_code ORDER BY reference_year), 0) - 1 AS gross_premiums_growth
FROM p
""")

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE fct_insurer_annual AS
WITH t AS (
  SELECT dgsfp_key, reference_year,
    MAX(CASE WHEN template = 'S.05.01' AND column_code = 'C0200' AND row_code = 'R0110' THEN value END) AS sfcr_gross_direct_premiums_written,
    MAX(CASE WHEN template = 'S.05.01' AND column_code = 'C0200' AND row_code = 'R0300' THEN value END) AS sfcr_net_premiums_earned,
    MAX(CASE WHEN template = 'S.05.01' AND column_code = 'C0200' AND row_code = 'R0400' THEN value END) AS sfcr_net_claims_incurred,
    COALESCE(MAX(CASE WHEN template = 'S.05.01' AND column_code = 'C0200' AND row_code = 'R1300' THEN value END),
             MAX(CASE WHEN template = 'S.05.01' AND column_code = 'C0200' AND row_code = 'R0550' THEN value END)
             + COALESCE(MAX(CASE WHEN template = 'S.05.01' AND column_code = 'C0200' AND row_code = 'R1210' THEN value END), 0)) AS sfcr_total_expenses
  FROM silver_sfcr_value GROUP BY ALL),
d AS (
  SELECT dgsfp_key, CAST(year AS INT) AS reference_year, nl_direct_premiums_written, nl_premiums_earned_net,
    nl_claims_net, nl_operating_expenses_net, nl_other_technical_expenses, nl_other_technical_income,
    (nl_claims_net + nl_operating_expenses_net + COALESCE(nl_other_technical_expenses, 0) - COALESCE(nl_other_technical_income, 0)) / NULLIF(nl_premiums_earned_net, 0) AS accounting_combined_ratio,
    eligible_own_funds_scr, scr, mcr, eligible_own_funds_scr / NULLIF(scr, 0) AS solvency_ratio
  FROM bronze_dgsfp_insurer WHERE dgsfp_key IN (SELECT dgsfp_key FROM dim_insurer))
SELECT i.short_name, i.perimeter, d.*, t.sfcr_gross_direct_premiums_written, t.sfcr_net_premiums_earned, t.sfcr_net_claims_incurred, t.sfcr_total_expenses,
  (t.sfcr_net_claims_incurred + t.sfcr_total_expenses) / NULLIF(t.sfcr_net_premiums_earned, 0) AS sfcr_combined_ratio_net,
  d.nl_direct_premiums_written / NULLIF(LAG(d.nl_direct_premiums_written) OVER (PARTITION BY d.dgsfp_key ORDER BY d.reference_year), 0) - 1 AS accounting_premiums_growth,
  d.solvency_ratio - 1 AS capital_buffer_over_minimum
FROM d JOIN dim_insurer i USING (dgsfp_key)
LEFT JOIN t USING (dgsfp_key, reference_year)
""")

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE fct_market_annual AS
WITH dg AS (
  SELECT CAST(year AS INT) AS reference_year,
    SUM(nl_direct_premiums_written) AS dgsfp_nl_direct_premiums_written,
    (SUM(nl_claims_net) + SUM(nl_operating_expenses_net) + SUM(COALESCE(nl_other_technical_expenses, 0)) - SUM(COALESCE(nl_other_technical_income, 0)))
      / NULLIF(SUM(nl_premiums_earned_net), 0) AS dgsfp_accounting_combined_ratio,
    COUNT_IF(nl_direct_premiums_written IS NOT NULL) AS dgsfp_entities_nonlife,
    SUM(eligible_own_funds_scr) / NULLIF(SUM(scr), 0) AS dgsfp_solvency_ratio_aggregate,
    PERCENTILE(eligible_own_funds_scr / NULLIF(scr, 0), 0.5) AS dgsfp_solvency_ratio_median,
    COUNT_IF(scr > 0) AS dgsfp_entities_solvency
  FROM bronze_dgsfp_insurer GROUP BY 1),
ei AS (
  SELECT CAST(reference_year AS INT) AS reference_year,
    MAX(CASE WHEN item_code = 'R0110' THEN value_meur END) * 1000 AS eiopa_gross_direct_premiums_written,
    (MAX(CASE WHEN item_code = 'R0400' THEN value_meur END)
     + COALESCE(MAX(CASE WHEN item_code = 'R1300' THEN value_meur END),
                MAX(CASE WHEN item_code = 'R0550' THEN value_meur END) + COALESCE(MAX(CASE WHEN item_code = 'R1210' THEN value_meur END), 0)))
      / NULLIF(MAX(CASE WHEN item_code = 'R0300' THEN value_meur END), 0) AS eiopa_combined_ratio_net
  FROM bronze_eiopa_pce GROUP BY 1)
SELECT dg.*, ei.eiopa_gross_direct_premiums_written, ei.eiopa_combined_ratio_net,
  dgsfp_nl_direct_premiums_written / NULLIF(LAG(dgsfp_nl_direct_premiums_written) OVER (ORDER BY dg.reference_year), 0) - 1 AS dgsfp_premiums_growth,
  ei.eiopa_gross_direct_premiums_written / NULLIF(LAG(ei.eiopa_gross_direct_premiums_written) OVER (ORDER BY dg.reference_year), 0) - 1 AS eiopa_premiums_growth
FROM dg LEFT JOIN ei USING (reference_year)
""")

# COMMAND ----------

display(spark.sql("SELECT short_name, reference_year, accounting_premiums_growth, sfcr_combined_ratio_net, accounting_combined_ratio, solvency_ratio FROM fct_insurer_annual ORDER BY short_name, reference_year"))
display(spark.sql("SELECT * FROM fct_market_annual ORDER BY reference_year"))
