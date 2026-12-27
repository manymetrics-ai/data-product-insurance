# data-product-insurance

Benchmark data product of the Spanish health and non-life insurance market, built from public data: the Solvency and Financial Condition Reports (SFCR) of each insurer, the statistics of the Directorate-General for Insurance and Pension Funds (DGSFP) and the insurance statistics of EIOPA. [Versión en español](README_ES.md).

## What it answers

- Premium growth by line of business (health, home, motor) against the market.
- Technical profitability (combined ratio) against peers.
- Capital buffer (solvency ratio) against peers, as a baseline for the Solvency II review applicable from 30 January 2027.

## How it is built

Independent product: its own repository, its own Databricks schema (`data_product_insurance`) and its own permissions. Common rules (naming, glossary, reference codes, contract schemas) come from [manymetrics-standards](https://github.com/manymetrics-ai/manymetrics-standards), pinned at v1.0.0 in `standards.lock.yaml`; the CI checks that local copies match.

| Folder | Contents |
|---|---|
| `00_policies/`, `01_glossary/` | Copies of the pinned version of manymetrics-standards |
| `10_product/insurance/` | Sources, contracts, pipelines, metric views and product card |
| `90_deploy/` | Databricks bundle |

Status: in construction. Prototype with public aggregated data; not an official statistic.

## Licence

MIT. The ODCS and ODPS JSON Schemas are copied from [bitol-io](https://github.com/bitol-io) under the Apache License 2.0, The Bitol Contributors.
