# Databricks notebook source
# MAGIC %md
# MAGIC # Integration with the employability data product (DS-20)
# MAGIC Reads the Gold output of `data_product_employability` through its data contract (`employability_output` v1.0.0):
# MAGIC read-only, no shared schema, no shared job. Builds `fct_health_sector_annual`: health insurance premiums (S.05.01 line 1,
# MAGIC medical expense) of the benchmark insurers next to the employment of graduates in health (ISCED-F 09, Spain, both sexes,
# MAGIC 25 to 34 years). The year is the only join key. This is interoperability between products, not a causal analysis.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "data_product_insurance")
dbutils.widgets.text("employability_schema", "data_product_employability")
c, s, e = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema"), dbutils.widgets.get("employability_schema")
spark.sql(f"USE {c}.{s}")

# COMMAND ----------

# Contract check: the fields this product consumes must exist in the producer's Gold table, with the expected filters.
needed = {"year_code", "field_of_education_code", "territory_code", "sex_code", "age_group_code", "employment_rate_pct", "unemployment_rate_pct", "cell_status_code"}
cols = set(spark.table(f"{c}.{e}.fct_labour_rates_by_field_annual").columns)
missing = needed - cols
if missing:
    raise RuntimeError(f"Employability contract broken, missing fields: {sorted(missing)}")

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE fct_health_sector_annual AS
WITH health AS (
  SELECT reference_year, dgsfp_key, gross_direct_premiums_written AS premiums, net_claims_incurred, expenses_incurred, net_premiums_earned
  FROM fct_insurer_lob_annual WHERE lob_code = '1'
),
cur AS (
  SELECT h.reference_year,
         SUM(h.premiums) AS health_premiums,
         COUNT(*) AS insurers,
         (SUM(h.net_claims_incurred) + SUM(h.expenses_incurred)) / NULLIF(SUM(h.net_premiums_earned), 0) AS health_combined_ratio_net,
         SUM(CASE WHEN p.dgsfp_key IS NOT NULL THEN h.premiums END) AS premiums_same_insurers,
         SUM(p.premiums) AS premiums_same_insurers_prev
  FROM health h LEFT JOIN health p ON p.dgsfp_key = h.dgsfp_key AND p.reference_year = h.reference_year - 1
  GROUP BY h.reference_year
),
emp AS (
  SELECT CAST(year_code AS INT) AS reference_year, employment_rate_pct, unemployment_rate_pct, cell_status_code
  FROM {c}.{e}.fct_labour_rates_by_field_annual
  WHERE field_of_education_code = '09' AND territory_code = 'ES' AND sex_code = 'T' AND age_group_code = 'Y25T34'
)
SELECT cur.reference_year,
       cur.health_premiums, cur.insurers, cur.health_combined_ratio_net,
       premiums_same_insurers / NULLIF(premiums_same_insurers_prev, 0) - 1 AS health_premiums_growth_same_insurers,
       emp.employment_rate_pct / 100 AS health_graduates_employment_rate,
       emp.unemployment_rate_pct / 100 AS health_graduates_unemployment_rate,
       emp.cell_status_code AS employment_cell_status,
       'insurance: S.05.01 line 1 (SFCR); employability: Gold fct_labour_rates_by_field_annual, contract employability_output 1.0.0 (INE EPA)' AS lineage_note
FROM cur JOIN emp ON emp.reference_year = cur.reference_year
""")
display(spark.table("fct_health_sector_annual").orderBy("reference_year"))
