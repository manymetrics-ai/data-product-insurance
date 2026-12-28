# insurance

Benchmark of the Spanish health and non-life insurance market: one focus insurer, chosen with a filter, against the rest of the market and a group of peers. Any insurer can be the focus; the repository does not single out any of them.

| Source | What it gives | Status |
|---|---|---|
| Solvency and Financial Condition Reports (SFCR) of each insurer, templates S.05.01 and S.23.01 | Premiums, claims and expenses by line of business; solvency ratio | Planned |
| Directorate-General for Insurance and Pension Funds (DGSFP), private insurance statistics | Official figures of the Spanish market by line | Planned |
| EIOPA insurance statistics by country | Spanish and EU market totals by line, quarterly | Planned |

Business questions, contracts, Gold tables and metric views are added story by story. All data are public and aggregated by insurer; no personal data.

## Bronze: figures from SFCR reports (DS-9)

| File | What it is |
|---|---|
| `ingest/sources.yaml` | Public sources, pages of each template, legal notices |
| `ingest/sfcr_cells.csv` | One row per figure as printed in the reports, with URL, page, extraction method (`pdf_text`, `ocr_tesseract`, `ocr_model`) and validation status. PDFs are never stored here |
| `ingest/checks.py` | Extraction checks: line sums, gross to net, expenses, SCR modules, SCR match, own funds, solvency ratio and match with the DGSFP book. CI fails if a cell fails |
| `ingest/dgsfp_extract.mjs` | Reads the DGSFP book of accounts (Access .mdb) and writes `dgsfp_insurers.csv` |
| `ingest/dgsfp_insurers.csv` | Every Spanish insurer, 2023 to 2025: non-life technical account (all lines together) and solvency (S.23.01), thousand EUR. Source: DGSFP, Libro de balances y cuentas |
| `ingest/eiopa_es_nonlife_pce.csv` | Spain, non-life, S.05.01 items 2023 to 2025 from EIOPA insurance statistics (solo, annual), EUR million. Source: EIOPA |
| `ingest/market_checks.py` | Checks for the DGSFP and EIOPA files; failed rows go to quarantine |
| `bronze/load_bronze_market.py` | Second task of the same job: writes `bronze_dgsfp_insurer`, `bronze_eiopa_pce` and their quarantine tables |
| `bronze/load_bronze_sfcr.py` | Databricks job `insurance_bronze_sfcr`: runs the checks and writes `bronze_sfcr_cell` and `quarantine_sfcr_cell` (full replace on each run) |

Deploy and run from `90_deploy`:

```bash
databricks bundle deploy -t dev
databricks bundle run insurance_bronze_sfcr -t dev
```

## Silver and Gold (DS-11 to DS-13)

| File | What it is |
|---|---|
| `reference/line_of_business.csv` | The 16 Solvency II non-life lines with their S.05.01 column, names in English and Spanish and family. Line 7 is never labelled as home |
| `reference/insurer.csv` | The five insurers of the benchmark with their DGSFP key and perimeter (health or multiline) |
| `silver_gold/build_silver_gold.py` | Third task of the job: `dim_line_of_business`, `dim_insurer`, `silver_sfcr_value` (original preferred over comparative, restatements flagged) and Gold `fct_insurer_lob_annual`, `fct_insurer_annual`, `fct_market_annual` |
| `contracts/output_gold.odcs.yaml` | Data contract of Gold (ODCS v3.2.0, draft) |

## Metric views and glossary (DS-12, DS-13)

| File | What it is |
|---|---|
| `metric_views/metric_insurer_annual.yaml` | Growth, accounting and Solvency II combined ratio, solvency by insurer and year |
| `metric_views/metric_insurer_lob_annual.yaml` | S.05.01 detail by insurer, year and line of business |
| `metric_views/metric_market_annual.yaml` | Market reference by year (DGSFP and EIOPA) |
| `metric_views/create_metric_views.py` | Job task that creates the three views in Unity Catalog |
| `glossary/terms.yaml` | 16 product terms in English and Spanish (shared terms stay in `01_glossary`) |
| `../../tests/test_silver_gold_local.py` | Local test of the Silver, Gold and metric view SQL with PySpark |

Ratios in the metric views are computed from sums, so a group of insurers gets the premium-weighted value.

## Dashboard (DS-14)

| File | What it is |
|---|---|
| `90_deploy/dashboards/build_dashboard.py` | Builds the dashboard definition; edit texts and queries here |
| `90_deploy/dashboards/insurance_benchmark.lvdash.json` | AI/BI dashboard, four pages, deployed with the bundle |
| `tests/test_dashboard_queries_local.py` | Local check of the dashboard queries with PySpark |
