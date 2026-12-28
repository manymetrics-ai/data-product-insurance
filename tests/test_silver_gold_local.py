import os,sys,re,pandas as pd
os.environ['PYSPARK_SUBMIT_ARGS']='--conf spark.sql.ansi.enabled=true pyspark-shell'
from pyspark.sql import SparkSession
spark=SparkSession.builder.master('local[1]').config('spark.sql.ansi.enabled','true').config('spark.ui.enabled','false').getOrCreate()
spark.sparkContext.setLogLevel('ERROR')
import os; base=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','10_product','insurance')  # local PySpark check, not run in CI
sys.path.insert(0,base+'/ingest'); import checks, market_checks as mc
checks.PATH=base+'/ingest/sfcr_cells.csv'
rows=checks.load(checks.PATH); st=checks.run(rows)
for r,x in zip(rows,st): r['validation_status']=x
b=pd.DataFrame(rows); b['value']=b.value.astype(float); b['reference_year']=b.reference_year.astype(int); b['source_report_year']=b.source_report_year.astype(int)
spark.createDataFrame(b[~b.validation_status.str.startswith('failed')].astype({'page':str})).createOrReplaceTempView('bronze_sfcr_cell')
def mk(rows,status,name,num):
    d=pd.DataFrame(rows); d['check_status']=status
    for c in num: d[c]=pd.to_numeric(d[c],errors='coerce')
    d=d.astype(object).where(pd.notnull(d),None); spark.createDataFrame(d[~d.check_status.str.startswith('failed')]).createOrReplaceTempView('bronze_'+name)
dg=mc.load(base+'/ingest/dgsfp_insurers.csv'); mk(dg,mc.check_dgsfp(dg),'dgsfp_insurer',["year","nl_direct_premiums_written","nl_premiums_earned_net","nl_claims_net","nl_operating_expenses_net","nl_other_technical_expenses","nl_other_technical_income","eligible_own_funds_scr","scr","mcr","solvency_ratio"])
ei=mc.load(base+'/ingest/eiopa_es_nonlife_pce.csv'); mk(ei,mc.check_eiopa(ei),'eiopa_pce',["reference_year","value_meur","submissions"])
for n,f in (('dim_line_of_business','line_of_business.csv'),('dim_insurer','insurer.csv')):
    spark.createDataFrame(pd.read_csv(base+'/reference/'+f,dtype=str).fillna('')).createOrReplaceTempView(n)
src=open(base+'/silver_gold/build_silver_gold.py').read()
for q in re.findall(r'spark\.sql\("""(.*?)"""\)',src,re.S):
    q=re.sub(r'CREATE OR REPLACE TABLE (\w+) AS','CREATE OR REPLACE TEMP VIEW \\1 AS',q)
    spark.sql(q)
pd.set_option('display.width',250)
print(spark.sql("select short_name,reference_year,round(accounting_premiums_growth*100,1) g,round(sfcr_combined_ratio_net*100,1) cr_sfcr,round(accounting_combined_ratio*100,1) cr_acc,round(solvency_ratio*100,1) solv from fct_insurer_annual order by short_name,reference_year").toPandas())
print(spark.sql("select reference_year,round(dgsfp_premiums_growth*100,1) g,round(dgsfp_accounting_combined_ratio*100,1) cr,round(dgsfp_solvency_ratio_aggregate*100,1) agg,round(dgsfp_solvency_ratio_median*100,1) med,dgsfp_entities_solvency n,round(eiopa_combined_ratio_net*100,1) ecr,round(eiopa_premiums_growth*100,1) eg from fct_market_annual order by 1").toPandas())
print(spark.sql("select dgsfp_key,reference_year,lob_code,round(combined_ratio_net*100,1) cr,round(gross_premiums_growth*100,1) g from fct_insurer_lob_annual where lob_code in ('1','7') order by 1,3,2").toPandas())
print(spark.sql("select count(*), sum(cast(restated as int)) from silver_sfcr_value").toPandas())
import yaml,glob
for f in sorted(glob.glob(base+'/metric_views/metric_*.yaml')):
    m=yaml.safe_load(open(f)); src=m['source'].split('.')[-1]
    if not spark.catalog.tableExists(src): print(f.split('/')[-1], 'skipped: built by its own test'); continue
    j=' '.join(f"LEFT JOIN {x['source'].split('.')[-1]} {x['name']} ON {x['on']}" for x in m.get('joins',[]))
    dims=', '.join(f"{d['expr']} AS {d['name']}" for d in m['dimensions'])
    meas=', '.join(f"{x['expr']} AS {x['name']}" for x in m['measures'])
    q=f"SELECT {dims}, {meas} FROM {src} source {j} GROUP BY ALL"
    r=spark.sql(q).toPandas(); print(f.split('/')[-1], r.shape)
spark.sql("SELECT perimeter, (SUM(nl_claims_net)+SUM(nl_operating_expenses_net)+SUM(COALESCE(nl_other_technical_expenses,0))-SUM(COALESCE(nl_other_technical_income,0)))/SUM(nl_premiums_earned_net) cr, SUM(eligible_own_funds_scr)/SUM(scr) solv FROM fct_insurer_annual WHERE reference_year=2025 GROUP BY 1").show()
