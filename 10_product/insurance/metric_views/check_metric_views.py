"""CI check: every metric view definition parses as YAML and has the keys Databricks needs."""
import glob, os, sys, yaml
here = os.path.dirname(os.path.abspath(__file__))
for f in sorted(glob.glob(os.path.join(here, "metric_*.yaml"))):
    m = yaml.safe_load(open(f, encoding="utf-8"))
    assert m.get("version") and m.get("source") and m.get("dimensions") and m.get("measures"), f
    print("ok", os.path.basename(f))
