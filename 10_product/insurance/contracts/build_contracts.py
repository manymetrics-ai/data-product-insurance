"""Builds the source contracts (ODCS v3.2.0) and the product card (ODPS v1.1.0) of the insurance benchmark (DS-11).
Run from this folder: python build_contracts.py. Validated in CI against the schemas in 00_policies."""
import os, yaml
HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = [{"server": "dev", "type": "databricks", "host": "https://dbc-603e49c2-97a5.cloud.databricks.com",
           "catalog": "workspace", "schema": "data_product_insurance"}]

def prop(name, ltype, desc, required=False, ptype=None):
    p = {"name": name, "logicalType": ltype, "physicalType": ptype or {"string": "string", "number": "double", "integer": "int"}[ltype], "description": desc}
    if required: p["required"] = True
    return p

def rule(name, desc, impl="ingest/checks.py"):
    return {"name": name, "type": "custom", "engine": "python", "implementation": f"{impl}: {name}", "description": desc}

def contract(cid, name, purpose, limitations, table, granularity, url, props, rules):
    return {"apiVersion": "v3.2.0", "kind": "DataContract", "id": cid, "name": name, "version": "1.0.0", "status": "active",
            "domain": "insurance",
            "description": {"purpose": purpose,
                            "usage": "Source contract of the Bronze layer: its quality rules run before Bronze; failing rows go to quarantine.",
                            "limitations": limitations},
            "tags": ["insurance", "source", "bronze"], "servers": SERVER,
            "schema": [{"name": table, "physicalName": table, "physicalType": "table", "businessName": name, "description": purpose,
                        "dataGranularityDescription": granularity,
                        "authoritativeDefinitions": [{"type": "businessDefinition", "url": url}],
                        "properties": props, "quality": rules}]}

S = "string"; N = "number"; I = "integer"
sfcr = contract("insurance_source_sfcr", "SFCR quantitative templates of the benchmark insurers",
    "Cells of templates S.05.01, S.23.01 and S.25.01 published in the annual Solvency and Financial Condition Report of five insurers.",
    "Public reports. Figures are cited with source and page; the PDFs are never republished. Some reports are scanned: those figures are read by an AI model (ocr_model) and pass the same checks.",
    "bronze_sfcr_cell", "One row per template cell, insurer and reference year",
    "https://www.eiopa.europa.eu/tools-and-data/supervisory-reporting-dpm-and-xbrl_en",
    [prop("entity", S, "Insurer short name", True), prop("dgsfp_key", S, "DGSFP register key", True),
     prop("template", S, "Solvency II template (S.05.01, S.23.01, S.25.01)", True), prop("row_code", S, "Template row code", True),
     prop("row_label", S, "Template row label"), prop("column_code", S, "Template column code", True), prop("column_label", S, "Template column label"),
     prop("value", N, "Value as published", True), prop("unit", S, "keur, pct or ratio", True),
     prop("reference_year", I, "Year the figure refers to", True), prop("source_report_year", I, "Year of the report it was read from", True),
     prop("figure_type", S, "original or comparative", True), prop("page", S, "PDF page"), prop("source_url", S, "Report URL", True),
     prop("extraction_method", S, "pdf_text, ocr_tesseract or ocr_model", True), prop("validation_status", S, "passed, reviewed, failed:<check> or unchecked", True),
     prop("reviewed_note", S, "Correction made after a failed check")],
    [rule("line_sum", "S.05.01: the lines add up to the total column (tolerance 2)"),
     rule("gross_net", "S.05.01: gross direct + accepted - reinsurers share = net, for premiums written, earned and claims"),
     rule("expenses_total", "S.05.01: R0550 + R1210 = R1300"),
     rule("scr_modules", "S.25.01: risk modules + diversification = basic SCR"),
     rule("scr_total", "S.25.01: basic SCR + operational risk + adjustments = SCR"),
     rule("scr_match", "S.23.01 R0580 equals S.25.01 R0200"),
     rule("solvency_ratio", "S.23.01: R0540 / R0580 matches R0620"),
     rule("dgsfp_match", "Own funds and SCR match the DGSFP book of accounts (tolerance 2)")])
dgsfp = contract("insurance_source_dgsfp", "DGSFP book of balance sheets and accounts",
    "Non-life technical account and solvency of every Spanish insurer, from the DGSFP 'Libro de balances y cuentas' (Access files).",
    "Public official data. Accounting perimeter (includes funeral insurance); no breakdown by line of business. Thousand EUR.",
    "bronze_dgsfp_insurer", "One row per DGSFP key and year",
    "https://dgsfp.mineco.gob.es/es/Paginas/Iniciocarrousel.aspx",
    [prop("dgsfp_key", S, "DGSFP register key", True), prop("name", S, "Entity name"), prop("year", I, "Reference year", True)] +
    [prop(c, N, d) for c, d in [("nl_direct_premiums_written", "Direct premiums (PT1)"), ("nl_premiums_earned_net", "Net earned premiums (PT8)"),
     ("nl_claims_net", "Net claims (PT26)"), ("nl_operating_expenses_net", "Net operating expenses (PT34)"),
     ("nl_other_technical_expenses", "Other technical expenses (PT40)"), ("nl_other_technical_income", "Other technical income (PT18)"),
     ("eligible_own_funds_scr", "Eligible own funds to meet the SCR (S.23.01 R0540)"), ("scr", "SCR (R0580)"), ("mcr", "MCR (R0600)"),
     ("solvency_ratio", "Published ratio of eligible own funds to SCR")]],
    [rule("key_format", "Key matches [CEMPR] followed by 4 digits", "ingest/market_checks.py"), rule("year_range", "Year between 2016 and the current year", "ingest/market_checks.py"),
     rule("solvency_ratio", "Own funds / SCR matches the published ratio (tolerance 0.001)", "ingest/market_checks.py"), rule("premiums_sign", "Premiums are not negative", "ingest/market_checks.py")])
eiopa = contract("insurance_source_eiopa", "EIOPA insurance statistics, Spain, non-life premiums, claims and expenses",
    "Country-level aggregate of template S.05.01 for Spanish solo undertakings, non-life, used as the market reference for the combined ratio.",
    "Public statistics; reproduction allowed with attribution to EIOPA. EUR million. No breakdown by line of business.",
    "bronze_eiopa_pce", "One row per year and S.05.01 item",
    "https://www.eiopa.europa.eu/tools-and-data/insurance-statistics_en",
    [prop("country", S, "Country code", True), prop("reference_year", I, "Reference year", True), prop("business_type", S, "Non-life", True),
     prop("item_code", S, "S.05.01 row code", True), prop("value_meur", N, "Value in EUR million", True), prop("submissions", I, "Number of reporting undertakings"),
     prop("source_file", S, "EIOPA file"), prop("extraction_date", S, "Download date")],
    [rule("gross_net", "Gross direct + accepted - reinsurers share = net", "ingest/market_checks.py"),
     rule("expenses_total", "R0550 + R1210 = R1300; if not, only R1300 goes to quarantine and the combined ratio uses R0550 + R1210", "ingest/market_checks.py")])

for c in (sfcr, dgsfp, eiopa):
    name = c["id"].replace("insurance_source_", "") + ".odcs.yaml"
    with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
        f.write("# Data contract (ODCS v3.2.0) of a source of the insurance benchmark (DS-11). Generated by build_contracts.py.\n")
        yaml.safe_dump(c, f, sort_keys=False, allow_unicode=True, width=120)

def dim(status, evidence): return {"status": status, "evidence": evidence}
odps = {"apiVersion": "v1.1.0", "kind": "DataProduct", "id": "insurance_benchmark", "name": "insurance_benchmark", "version": "1.0.0",
  "status": "active", "domain": "insurance", "type": "aggregate",
  "description": {"purpose": "Benchmark of five Spanish health and non-life insurers against the market: premium growth, combined ratio and solvency.",
    "usage": "Query the metric views, the AI/BI dashboard or the Genie agent. Name the source and year next to every figure.",
    "limitations": "Public sources only. Home insurance is not published by insurer; line 7 is 'Fire and other damage to property'. Accounting and Solvency II measures are never mixed."},
  "tags": ["insurance", "benchmark", "public_data"],
  "context": {"instructions": "Use metric_insurer_annual for insurer cards, metric_insurer_lob_annual for the detail by line and metric_market_annual for the market reference. Use silver_sfcr_value only for source, page, extraction method or validation status.",
    "verifiedStatements": [
      {"question": "Which insurer has the lowest Solvency II combined ratio in 2025 and how does it compare with the market?", "answer": "SegurCaixa Adeslas 91.0 % against 94.0 % for the market (EIOPA)."},
      {"question": "Which insurer grew most in premiums in 2025?", "answer": "ASISA, +21.7 % (DGSFP accounting); market +7.6 %."},
      {"question": "What is the market solvency reference in 2025?", "answer": "Premium-weighted aggregate 237.9 %; the median (246.0 %) only as a note."}],
    "constraints": [{"constraint": "Never call line 7 home insurance."},
                    {"constraint": "Do not mix the DGSFP accounting combined ratio with the S.05.01 combined ratio without naming both."},
                    {"constraint": "Say when a figure does not exist instead of estimating it."}]},
  "inputPorts": [{"name": n, "version": "1.0.0", "contractId": f"insurance_source_{n}"} for n in ("sfcr", "dgsfp", "eiopa")]
                + [{"name": "employability_gold", "version": "1.0.0", "contractId": "employability_output"}],
  "outputPorts": [{"name": "gold", "description": "Gold facts, metric views, dashboard and Genie agent", "type": "tables", "version": "1.0.0", "contractId": "insurance_output_gold"}],
  "team": {"name": "manymetrics.ai"},
  "support": [{"channel": "issues", "url": "https://github.com/manymetrics-ai/data-product-insurance/issues"}],
  "customProperties": [
    {"property": "d1_business_value", "value": dim("met", "Seven business questions approved by the owner; verified questions in context")},
    {"property": "d2_ownership", "value": dim("met", "Single owner manymetrics.ai in the card and every contract")},
    {"property": "d3_data_architecture", "value": dim("met", "Bronze with quarantine, Silver, Gold, metric views, dashboard; housekeeping by full replace on every run")},
    {"property": "d4_data_quality", "value": dim("met", "Checks of the source contracts run in CI and before Bronze; failing rows in quarantine")},
    {"property": "d5_data_ai_governance", "value": dim("partial", "Genie agent with instructions and test questions; AI risk classification pending")},
    {"property": "d6_metadata_semantics", "value": dim("met", "Product glossary of 16 terms plus the shared glossary; metric views with synonyms")},
    {"property": "d7_contracts_interoperability", "value": dim("met", "ODCS v3.2.0 contracts for three sources and the Gold output, validated in CI; S.05.01 line codes and DGSFP keys as common keys")},
    {"property": "d8_security_privacy", "value": dim("met", "Public aggregated data only, no personal data")},
    {"property": "d9_operations_performance", "value": dim("partial", "Serverless job of four tasks, about 1 minute; annual update after SFCR publication (April)")},
    {"property": "ar_ai_readiness", "value": dim("met", "Metric views and Genie agent with verified questions")}]}
with open(os.path.join(HERE, "..", "odps.yaml"), "w", encoding="utf-8") as f:
    f.write("# Product card in Open Data Product Standard (ODPS) v1.1.0 format (DS-11). Generated by contracts/build_contracts.py.\n")
    yaml.safe_dump(odps, f, sort_keys=False, allow_unicode=True, width=120)
print("written 3 source contracts and odps.yaml")
