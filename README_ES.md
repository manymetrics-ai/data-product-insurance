# data-product-insurance

Producto de datos de benchmark del mercado asegurador español de salud y no vida, construido con datos públicos: los informes sobre la situación financiera y de solvencia (SFCR) de cada aseguradora, la estadística de la Dirección General de Seguros y Fondos de Pensiones (DGSFP) y las estadísticas de seguros de EIOPA. [English version](README.md).

## Qué responde

- Crecimiento de primas por línea de negocio (salud, hogar, autos) frente al mercado.
- Rentabilidad técnica (ratio combinado) frente a los pares.
- Colchón de capital (ratio de solvencia) frente a los pares, como línea base ante la revisión de Solvencia II aplicable desde el 30 de enero de 2027.

## Cómo se construye

Producto independiente: su propio repositorio, su propio esquema en Databricks (`data_product_insurance`) y sus propios permisos. Las reglas comunes (nombres, glosario, códigos de referencia, esquemas de contratos) vienen de [manymetrics-standards](https://github.com/manymetrics-ai/manymetrics-standards), en la versión v1.0.0 fijada en `standards.lock.yaml`; la CI comprueba que las copias locales coinciden.

| Carpeta | Contenido |
|---|---|
| `00_policies/`, `01_glossary/` | Copias de la versión fijada de manymetrics-standards |
| `10_product/insurance/` | Fuentes, contratos, pipelines, metric views y ficha del producto |
| `90_deploy/` | Bundle de Databricks |

Estado: en construcción. Prototipo con estadísticas públicas agregadas; no es una estadística oficial.

## Arquitectura

Vista lógica: de dónde vienen los datos, qué garantiza el producto y quién lo usa.

```mermaid
flowchart LR
  subgraph S["Fuentes públicas"]
    SFCR["Informes SFCR de 5 aseguradoras<br/>S.05.01, S.23.01, S.25.01"]
    DGS["DGSFP<br/>libro de balances y cuentas"]
    EIO["EIOPA<br/>estadísticas de seguros"]
  end
  subgraph P["Producto de datos: benchmark de seguros"]
    C["Contratos de datos (ODCS)<br/>y ficha del producto (ODPS)"]
    Q["Controles de calidad<br/>y cuarentena"]
    M["Metric views<br/>una definición por cifra"]
  end
  subgraph X["Otro producto de datos"]
    EMP["Empleabilidad<br/>contrato de salida Gold 1.0.0"]
  end
  subgraph U["Quién lo usa"]
    D["Panel AI/BI"]
    G["Agente Genie: preguntas en español"]
    R["Presentación ejecutiva"]
  end
  SFCR --> C
  DGS --> C
  EIO --> C
  C --> Q --> M
  EMP -- "puerto de entrada de solo lectura" --> M
  M --> D
  M --> G
  M --> R
```

Vista técnica: cómo se ejecuta en Databricks y cómo se comprueba cada cambio.

```mermaid
flowchart LR
  subgraph GH["GitHub"]
    PR["Pull request"] --> CI["CI<br/>contratos, glosario,<br/>versión de estándares, pruebas"]
  end
  CI -- "merge y despliegue:<br/>databricks bundle deploy" --> BUN["Bundle · 90_deploy/databricks.yml"]
  subgraph DBX["Databricks · Unity Catalog · esquema data_product_insurance"]
    JOB["Job insurance_bronze_sfcr<br/>6 tareas serverless"]
    T1["load_bronze_sfcr"] --> B1[("bronze_sfcr_cell")]
    T1 --> Q1[("quarantine_sfcr_cell")]
    T2["load_bronze_market"] --> B2[("bronze_dgsfp_insurer<br/>bronze_eiopa_pce")]
    T2 --> Q2[("quarantine_*")]
    B1 --> T3["build_silver_gold"]
    B2 --> T3
    T3 --> SI[("Silver · silver_sfcr_value")]
    SI --> GO[("Gold · dim_insurer, dim_line_of_business<br/>fct_insurer_annual, fct_insurer_lob_annual,<br/>fct_market_annual")]
    GO --> T4["build_health_sector"]
    EG[("data_product_employability<br/>fct_labour_rates_by_field_annual")] -. "puerto de entrada" .-> T4
    T4 --> HS[("Gold · fct_health_sector_annual")]
    HS --> T5["create_metric_views"]
    GO --> T5
    T5 --> MV["Metric views · metric_*"]
    MV --> DASH["Panel AI/BI"]
    MV --> GEN["Genie"]
    T6["housekeeping<br/>reemplaza tablas, conserva 3 años,<br/>VACUUM"] -.-> SI
    T6 -.-> GO
  end
  BUN --> JOB
  JOB --> T1
  JOB --> T2
  JOB --> T6
```

## Modelo de datos

Modelo conceptual: las entidades de negocio y cómo se relacionan.

```mermaid
erDiagram
  ASEGURADORA ||--o{ CIFRA_SFCR : "publica en su SFCR"
  LINEA_DE_NEGOCIO ||--o{ CIFRA_SFCR : "clasifica"
  ASEGURADORA ||--o{ RESULTADO_ANUAL : "tiene"
  ASEGURADORA ||--o{ RESULTADO_ANUAL_POR_LINEA : "tiene"
  LINEA_DE_NEGOCIO ||--o{ RESULTADO_ANUAL_POR_LINEA : "agrupa"
  MERCADO_ANUAL ||--o{ RESULTADO_ANUAL : "es la referencia de"
  RESULTADO_ANUAL_POR_LINEA }o--|| SECTOR_SALUD_ANUAL : "la línea de gastos médicos suma"
  EMPLEO_TITULADOS_ANUAL ||--|| SECTOR_SALUD_ANUAL : "se lee junto a (producto de empleabilidad)"
```

Modelo lógico: tablas Gold de `data_product_insurance`, con claves y columnas principales. La lista completa de columnas, tipos y reglas está en el contrato de salida `10_product/insurance/contracts/output_gold.odcs.yaml`.

```mermaid
erDiagram
  dim_insurer ||--o{ fct_insurer_annual : "dgsfp_key"
  dim_insurer ||--o{ fct_insurer_lob_annual : "dgsfp_key"
  dim_line_of_business ||--o{ fct_insurer_lob_annual : "lob_code"
  fct_market_annual ||--o{ fct_insurer_annual : "reference_year"
  fct_insurer_lob_annual }o--|| fct_health_sector_annual : "reference_year, lob_code 1"
  dim_insurer {
    string dgsfp_key PK "clave del registro DGSFP"
    string short_name
    string legal_name
    string perimeter "salud o multirramo"
  }
  dim_line_of_business {
    string lob_code PK "línea de Solvencia II, 1 a 16"
    string s0501_column
    string name_en
    string name_es
    string family "salud, autos, daños, RC, otros"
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
    number health_graduates_employment_rate "del producto de empleabilidad"
    number health_graduates_unemployment_rate "del producto de empleabilidad"
  }
```

Antes de Gold, `silver_sfcr_value` guarda una fila por cifra (aseguradora, plantilla, fila, columna y año) con su URL, página, método de extracción y estado de validación, así que cada cifra de Gold se puede rastrear hasta su informe y su página.

## Licencia y aviso sobre los datos

MIT para el código, las consultas, los contratos y la documentación de este repositorio. Los esquemas JSON de ODCS y ODPS se copian de [bitol-io](https://github.com/bitol-io) con licencia Apache 2.0, The Bitol Contributors.

La licencia MIT no cubre datos de terceros. Las cifras son datos citados de documentos públicos que la normativa obliga a publicar (los informes sobre la situación financiera y de solvencia de las aseguradoras, las cuentas de la DGSFP y las estadísticas de EIOPA), cada una con su enlace y página. manymetrics.ai no las licencia y los documentos de origen no se guardan aquí. Los nombres de las aseguradoras son marcas de sus propietarios; manymetrics.ai no tiene relación con ninguna de ellas. Es una demostración con datos públicos, no una estadística oficial ni asesoramiento financiero. Detalle en [NOTICE](NOTICE).
