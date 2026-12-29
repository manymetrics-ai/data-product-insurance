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

## Architecture

Logical view: where the data comes from, what the product guarantees and who uses it.

```mermaid
flowchart LR
  subgraph S["Public sources"]
    SFCR["SFCR reports of 5 insurers<br/>S.05.01, S.23.01, S.25.01"]
    DGS["DGSFP<br/>balance sheets and accounts book"]
    EIO["EIOPA<br/>insurance statistics"]
  end
  subgraph P["Data product: insurance benchmark"]
    C["Data contracts (ODCS)<br/>and product card (ODPS)"]
    Q["Quality checks<br/>and quarantine"]
    M["Metric views<br/>one definition per figure"]
  end
  subgraph X["Other data product"]
    EMP["Employability<br/>Gold output contract 1.0.0"]
  end
  subgraph U["Who uses it"]
    D["AI/BI dashboard"]
    G["Genie agent: questions in Spanish"]
    R["Executive presentation"]
  end
  SFCR --> C
  DGS --> C
  EIO --> C
  C --> Q --> M
  EMP -- "read-only input port" --> M
  M --> D
  M --> G
  M --> R
```

Technical view: how it runs in Databricks and how every change is checked.

```mermaid
flowchart LR
  subgraph GH["GitHub"]
    PR["Pull request"] --> CI["CI<br/>contracts, glossary,<br/>standards version, tests"]
  end
  CI -- "merge, then deploy:<br/>databricks bundle deploy" --> BUN["Bundle · 90_deploy/databricks.yml"]
  subgraph DBX["Databricks · Unity Catalog · schema data_product_insurance"]
    JOB["Job insurance_bronze_sfcr<br/>6 serverless tasks"]
    T1["load_bronze_sfcr"] --> B1[("bronze_sfcr_cell")]
    T1 --> Q1[("quarantine_sfcr_cell")]
    T2["load_bronze_market"] --> B2[("bronze_dgsfp_insurer<br/>bronze_eiopa_pce")]
    T2 --> Q2[("quarantine_*")]
    B1 --> T3["build_silver_gold"]
    B2 --> T3
    T3 --> SI[("Silver · silver_sfcr_value")]
    SI --> GO[("Gold · dim_insurer, dim_line_of_business<br/>fct_insurer_annual, fct_insurer_lob_annual,<br/>fct_market_annual")]
    GO --> T4["build_health_sector"]
    EG[("data_product_employability<br/>fct_labour_rates_by_field_annual")] -. "input port" .-> T4
    T4 --> HS[("Gold · fct_health_sector_annual")]
    HS --> T5["create_metric_views"]
    GO --> T5
    T5 --> MV["Metric views · metric_*"]
    MV --> DASH["AI/BI dashboard"]
    MV --> GEN["Genie"]
    T6["housekeeping<br/>replaces tables, keeps 3 years,<br/>VACUUM"] -.-> SI
    T6 -.-> GO
  end
  BUN --> JOB
  JOB --> T1
  JOB --> T2
  JOB --> T6
```

## Licence

MIT. The ODCS and ODPS JSON Schemas are copied from [bitol-io](https://github.com/bitol-io) under the Apache License 2.0, The Bitol Contributors.
