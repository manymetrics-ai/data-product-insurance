# Local check of the dashboard queries: MEASURE() is replaced by the metric view expression. Not run in CI.
import re,yaml,glob,json,os
__file__=os.path.abspath('tests/test_silver_gold_local.py'); exec(open(__file__).read())
mv={}
for f in glob.glob('10_product/insurance/metric_views/metric_*.yaml'):
    m=yaml.safe_load(open(f)); n=os.path.basename(f)[:-5]
    mv[n]=(m['source'].split('.')[-1],{x['name']:x['expr'] for x in m['dimensions']},{x['name']:x['expr'] for x in m['measures']},m.get('joins',[]))
d=json.load(open('90_deploy/dashboards/insurance_benchmark.lvdash.json'))
for ds in d['datasets']:
    sql=''.join(ds['queryLines']).replace('workspace.data_product_insurance.','')
    for n,(src,dims,meas,joins) in mv.items():
        if n not in sql: continue
        j=' '.join(f"LEFT JOIN {x['source'].split('.')[-1]} {x['name']} ON {x['on']}" for x in joins)
        sel=', '.join([f"{e} AS {k}" for k,e in dims.items()]+[f"{e} AS __m_{k}" for k,e in meas.items()])
        # emulate: pre-aggregate at full dimension grain is wrong for ratios; instead inline exprs
        rest=', '.join(f"source.{c}" for c in spark.table(src).columns if c not in dims)
        sql=sql.replace(f"FROM {n}",f"FROM (SELECT {', '.join(f'{e} AS {k}' for k,e in dims.items())}, {rest} FROM {src} source {j}) mvsrc")
        for k,e in meas.items():
            e2=re.sub(r'\bsource\.','',e); sql=sql.replace(f"MEASURE({k})",f"({e2})")
    if 'bronze' in sql or 'quarantine' in sql: continue
    print(ds['name']); spark.sql(sql).orderBy(*spark.sql(sql).columns[:2]).show(30,truncate=False)
