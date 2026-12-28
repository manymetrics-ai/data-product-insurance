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
| `bronze/load_bronze_sfcr.py` | Databricks job `insurance_bronze_sfcr`: runs the checks and writes `bronze_sfcr_cell` and `quarantine_sfcr_cell` (full replace on each run) |

Deploy and run from `90_deploy`:

```bash
databricks bundle deploy -t dev
databricks bundle run insurance_bronze_sfcr -t dev
```
