# Local check of the DS-20 SQL. The employability Gold table is replaced by the rows read with Genie One on 28/12/2026.
import os, re
__file__ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_silver_gold_local.py'))
exec(open(__file__).read())
rows = [("2025","09","ES","T","Y25T34",83.97,7.20,"ok"),("2024","09","ES","T","Y25T34",81.72,9.93,"ok"),("2025","09","ES","T","Y16T24",47.53,23.74,"ok")]
spark.createDataFrame(rows, "year_code string, field_of_education_code string, territory_code string, sex_code string, age_group_code string, employment_rate_pct double, unemployment_rate_pct double, cell_status_code string").createOrReplaceTempView("emp_fct")
src = open(os.path.join(os.path.dirname(__file__), '..', '10_product', 'insurance', 'cross_domain', 'build_health_sector.py')).read()
sql = re.search(r'spark\.sql\(f"""(.*?)"""\)', src, re.S).group(1)
sql = sql.replace('CREATE OR REPLACE TABLE fct_health_sector_annual AS', 'CREATE OR REPLACE TEMP VIEW fct_health_sector_annual AS').replace('{c}.{e}.fct_labour_rates_by_field_annual', 'emp_fct')
spark.sql(sql)
print(spark.sql("SELECT reference_year, insurers, ROUND(health_premiums) p, ROUND(health_premiums_growth_same_insurers*100,1) g, ROUND(health_combined_ratio_net*100,1) cr, health_graduates_employment_rate e, health_graduates_unemployment_rate u FROM fct_health_sector_annual ORDER BY 1").toPandas().to_string())
r = spark.sql("SELECT reference_year, " + ", ".join(f"{x['expr']} AS {x['name']}" for x in yaml.safe_load(open(os.path.join(os.path.dirname(__file__), '..', '10_product', 'insurance', 'metric_views', 'metric_health_sector_annual.yaml')))['measures']) + " FROM fct_health_sector_annual GROUP BY ALL ORDER BY 1").toPandas()
print(r.to_string())
