# data-product-insurance

Benchmark data product of the Spanish health and non-life insurance market, built from public data: the Solvency and Financial Condition Reports (SFCR) of each insurer, the statistics of the Directorate-General for Insurance and Pension Funds (DGSFP) and the insurance statistics of EIOPA. [Versión en español](README_ES.md).

> **Prototype.** Public prototype by manymetrics.ai with public, aggregated data. It is not an official statistic, not financial advice and not affiliated with any insurer or publisher listed here.

![AI/BI dashboard: position against the market, 2025](10_product/insurance/report/figures/insurance_dashboard_market.jpg)

*AI/BI dashboard built on the metric views of this product: each insurer against the market reference (in orange), same measure, 2025 (in Spanish).*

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

Status: prototype. Public aggregated data; not an official statistic.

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

## Data model

Conceptual model: the business entities and how they relate.

```mermaid
erDiagram
  INSURER ||--o{ SFCR_FIGURE : "publishes in its SFCR"
  LINE_OF_BUSINESS ||--o{ SFCR_FIGURE : "classifies"
  INSURER ||--o{ INSURER_YEAR : "has a yearly result"
  INSURER ||--o{ INSURER_LINE_YEAR : "has a yearly result by line"
  LINE_OF_BUSINESS ||--o{ INSURER_LINE_YEAR : "groups"
  MARKET_YEAR ||--o{ INSURER_YEAR : "is the reference for"
  INSURER_LINE_YEAR }o--|| HEALTH_SECTOR_YEAR : "medical expense line adds up to"
  GRADUATE_EMPLOYMENT_YEAR ||--|| HEALTH_SECTOR_YEAR : "is read with (employability product)"
```

Logical model: Gold tables in `data_product_insurance`, with keys and main columns. The full list of columns, types and rules is in the output contract `10_product/insurance/contracts/output_gold.odcs.yaml`.

```mermaid
erDiagram
  dim_insurer ||--o{ fct_insurer_annual : "dgsfp_key"
  dim_insurer ||--o{ fct_insurer_lob_annual : "dgsfp_key"
  dim_line_of_business ||--o{ fct_insurer_lob_annual : "lob_code"
  fct_market_annual ||--o{ fct_insurer_annual : "reference_year"
  fct_insurer_lob_annual }o--|| fct_health_sector_annual : "reference_year, lob_code 1"
  dim_insurer {
    string dgsfp_key PK "DGSFP register key"
    string short_name
    string legal_name
    string perimeter "health or multiline"
  }
  dim_line_of_business {
    string lob_code PK "Solvency II line 1 to 16"
    string s0501_column
    string name_en
    string name_es
    string family "health, motor, property, liability, other"
  }
  fct_insurer_annual {
    string dgsfp_key PK,FK
    int reference_year PK
    number nl_direct_premiums_written "DGSFP"
    number accounting_combined_ratio "DGSFP"
    number accounting_premiums_growth
    number sfcr_combined_ratio_net "S.05.01"
    number eligible_own_funds_scr "S.23.01"
    number scr "S.23.01"
    number solvency_ratio
  }
  fct_insurer_lob_annual {
    string dgsfp_key PK,FK
    int reference_year PK
    string lob_code PK,FK
    number gross_direct_premiums_written "S.05.01 R0110"
    number net_premiums_earned "S.05.01 R0300"
    number net_claims_incurred "S.05.01 R0400"
    number expenses_incurred "S.05.01 R0550"
    number combined_ratio_net
    number gross_premiums_growth
  }
  fct_market_annual {
    int reference_year PK
    number dgsfp_nl_direct_premiums_written
    number dgsfp_accounting_combined_ratio
    number dgsfp_solvency_ratio_aggregate
    number eiopa_gross_direct_premiums_written
    number eiopa_combined_ratio_net
  }
  fct_health_sector_annual {
    int reference_year PK
    number health_premiums
    int insurers
    number health_combined_ratio_net
    number health_premiums_growth_same_insurers
    number health_graduates_employment_rate "from employability"
    number health_graduates_unemployment_rate "from employability"
  }
```

Upstream of Gold, `silver_sfcr_value` keeps one row per figure (insurer, template, row, column, year) with its source URL, page, extraction method and validation status, so every Gold figure can be traced to its report and page.

## Findings

Figures for 2025. The five insurers are peers in the benchmark; no one is the reference case.

**All five insurers are well above the legal solvency minimum.** Their solvency ratios range from 172.9 % to 228.2 % (S.23.01), against a legal minimum of 100 %. The aggregate of the Spanish market is 237.9 % (DGSFP).

**The technical business of the five is profitable and close to the market.** Their net combined ratio for total non-life ranges from 91.0 % to 95.9 % (S.05.01), against 94.0 % for Spain (EIOPA). Below 100 %, premiums cover claims and expenses.

**Growth is where they differ most.** Non-life premiums of the market grew 7.6 % (DGSFP accounts); among the five, growth ranges from −7.9 % to 21.7 %.

![AI/BI dashboard: evolution 2024 to 2025](10_product/insurance/report/figures/insurance_dashboard_evolution.jpg)

*Same measure in both years for each insurer. One insurer publishes no 2024 comparative in its 2025 report, so only its 2025 value is shown.*

## Data quality

Every figure taken from an SFCR carries its source URL, page, extraction method and validation status. Of 1,067 figures, 472 come from the PDF text and 595 from a visual reading by an AI model that is then checked by the same controls. 1,046 pass the controls, 18 were corrected after a control and carry a note, and 3 have no control that covers them. Rows that fail go to quarantine and never reach Gold: 0 from the SFCR reports, 5 from the DGSFP book and 1 from EIOPA, reviewed before the next load.

![AI/BI dashboard: quality and traceability](10_product/insurance/report/figures/insurance_dashboard_quality.jpg)

## Licence and data notice

MIT for the code, queries, contracts and documentation of this repository. The ODCS and ODPS JSON Schemas are copied from [bitol-io](https://github.com/bitol-io) under the Apache License 2.0, The Bitol Contributors.

The MIT licence does not cover third-party data. The figures are cited facts from public documents that the regulation requires to be published (the insurers' Solvency and Financial Condition Reports, the DGSFP accounts and EIOPA statistics), each with its source URL and page. They are not licensed by manymetrics.ai and the source documents are not stored here. Insurer names are trademarks of their owners; manymetrics.ai has no relationship with any of them. This is a demonstration with public data, not an official statistic and not financial advice. Details in [NOTICE](NOTICE).
