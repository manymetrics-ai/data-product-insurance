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

## Licencia

MIT. Los esquemas JSON de ODCS y ODPS se copian de [bitol-io](https://github.com/bitol-io) con licencia Apache 2.0, The Bitol Contributors.
