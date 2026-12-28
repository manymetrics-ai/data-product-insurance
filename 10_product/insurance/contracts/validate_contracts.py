"""Validates every ODCS contract and the ODPS card against the pinned schemas (run in CI)."""
import glob, json, os, sys, yaml, jsonschema
root = sys.argv[1] if len(sys.argv) > 1 else "."
odcs = json.load(open(os.path.join(root, "00_policies", "odcs-json-schema-v3.2.0.json")))
odps = json.load(open(os.path.join(root, "00_policies", "odps-json-schema-v1.1.0.json")))
for f in sorted(glob.glob(os.path.join(root, "10_product", "insurance", "contracts", "*.odcs.yaml"))):
    jsonschema.validate(yaml.safe_load(open(f)), odcs); print("ok", os.path.basename(f))
jsonschema.validate(yaml.safe_load(open(os.path.join(root, "10_product", "insurance", "odps.yaml"))), odps); print("ok odps.yaml")
