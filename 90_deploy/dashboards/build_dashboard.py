"""Builds insurance_benchmark.lvdash.json (DS-14). Run: python build_dashboard.py
Edit texts and queries here, not in the JSON. Catalog and schema are fixed to the dev target."""
import json, os
S = "workspace.data_product_insurance"
YEAR_DEFAULT, INSURER_DEFAULT = "2025", "ASISA"  # first insurer in alphabetical order: no insurer is featured
NOTE = "Fuentes: informes SFCR de cada entidad, libro de balances y cuentas de la DGSFP, estadísticas de EIOPA. Miles de euros salvo indicación."

def q(*lines): return [l + "\n" for l in lines[:-1]] + [lines[-1]]
DATASETS = [
 ("ds_ins", "Entidades por año", q(
  "SELECT insurer, perimeter, CAST(reference_year AS STRING) AS reference_year,",
  "  ROUND(MEASURE(accounting_premiums_growth) * 100, 1) AS growth_pct,",
  "  ROUND(MEASURE(accounting_combined_ratio) * 100, 1) AS accounting_cr_pct,",
  "  ROUND(MEASURE(sfcr_combined_ratio_net) * 100, 1) AS sfcr_cr_pct,",
  "  ROUND(MEASURE(solvency_ratio) * 100, 1) AS solvency_pct,",
  "  ROUND(MEASURE(capital_buffer_over_minimum) * 100, 1) AS buffer_pct",
  f"FROM {S}.metric_insurer_annual", "GROUP BY ALL")),
 ("ds_ins_txt", "Entidades por año, texto para indicadores", q(
  "SELECT insurer, reference_year,",
  "  REPLACE(FORMAT_NUMBER(growth_pct, 1), '.', ',') AS growth_txt,",
  "  REPLACE(FORMAT_NUMBER(sfcr_cr_pct, 1), '.', ',') AS sfcr_cr_txt,",
  "  REPLACE(FORMAT_NUMBER(solvency_pct, 1), '.', ',') AS solvency_txt",
  "FROM (SELECT insurer, CAST(reference_year AS STRING) AS reference_year,",
  "    ROUND(MEASURE(accounting_premiums_growth) * 100, 1) AS growth_pct,",
  "    ROUND(MEASURE(sfcr_combined_ratio_net) * 100, 1) AS sfcr_cr_pct,",
  "    ROUND(MEASURE(solvency_ratio) * 100, 1) AS solvency_pct",
  f"  FROM {S}.metric_insurer_annual GROUP BY ALL)")),
 ("ds_mkt_txt", "Mercado por año, texto para indicadores", q(
  "SELECT reference_year,",
  "  REPLACE(FORMAT_NUMBER(growth_pct, 1), '.', ',') AS growth_txt,",
  "  REPLACE(FORMAT_NUMBER(sfcr_cr_pct, 1), '.', ',') AS sfcr_cr_txt,",
  "  REPLACE(FORMAT_NUMBER(solvency_pct, 1), '.', ',') AS solvency_txt",
  "FROM (SELECT CAST(reference_year AS STRING) AS reference_year,",
  "    ROUND(MEASURE(market_premiums_growth_accounting) * 100, 1) AS growth_pct,",
  "    ROUND(MEASURE(market_combined_ratio_s0501) * 100, 1) AS sfcr_cr_pct,",
  "    ROUND(MEASURE(market_solvency_ratio_aggregate) * 100, 1) AS solvency_pct",
  f"  FROM {S}.metric_market_annual GROUP BY ALL)")),
 ("ds_mkt", "Mercado por año", q(
  "SELECT CAST(reference_year AS STRING) AS reference_year,",
  "  ROUND(MEASURE(market_premiums_growth_accounting) * 100, 1) AS growth_pct,",
  "  ROUND(MEASURE(market_combined_ratio_s0501) * 100, 1) AS sfcr_cr_pct,",
  "  ROUND(MEASURE(market_solvency_ratio_aggregate) * 100, 1) AS solvency_pct,",
  "  ROUND(MEASURE(market_solvency_ratio_median) * 100, 1) AS solvency_median_pct",
  f"FROM {S}.metric_market_annual", "GROUP BY ALL")),
 ("ds_bar", "Entidades y mercado", q(
  "WITH i AS (SELECT insurer AS entity, 'Entidad' AS entity_type, CAST(reference_year AS STRING) AS reference_year,",
  "    ROUND(MEASURE(accounting_premiums_growth) * 100, 1) AS growth_pct,",
  "    ROUND(MEASURE(sfcr_combined_ratio_net) * 100, 1) AS sfcr_cr_pct,",
  "    ROUND(MEASURE(solvency_ratio) * 100, 1) AS solvency_pct",
  f"  FROM {S}.metric_insurer_annual GROUP BY ALL),",
  "m AS (SELECT 'Mercado' AS entity, 'Mercado' AS entity_type, CAST(reference_year AS STRING) AS reference_year,",
  "    ROUND(MEASURE(market_premiums_growth_accounting) * 100, 1) AS growth_pct,",
  "    ROUND(MEASURE(market_combined_ratio_s0501) * 100, 1) AS sfcr_cr_pct,",
  "    ROUND(MEASURE(market_solvency_ratio_aggregate) * 100, 1) AS solvency_pct",
  f"  FROM {S}.metric_market_annual GROUP BY ALL)",
  "SELECT * FROM i UNION ALL SELECT * FROM m")),
 ("ds_evo", "Entidades 2024 y 2025", q(
  "SELECT insurer, perimeter, CAST(reference_year AS STRING) AS reference_year,",
  "  ROUND(MEASURE(accounting_combined_ratio) * 100, 1) AS accounting_cr_pct,",
  "  ROUND(MEASURE(sfcr_combined_ratio_net) * 100, 1) AS sfcr_cr_pct,",
  "  ROUND(MEASURE(solvency_ratio) * 100, 1) AS solvency_pct",
  f"FROM {S}.metric_insurer_annual", "WHERE reference_year IN (2024, 2025)", "GROUP BY ALL")),
 ("ds_lob", "Detalle por línea de negocio", q(
  "WITH l AS (SELECT insurer, line_of_business, lob_code, CAST(reference_year AS STRING) AS reference_year,",
  "  ROUND(MEASURE(gross_direct_premiums_written), 0) AS gross_premiums,",
  "  ROUND(MEASURE(gross_premiums_growth) * 100, 1) AS growth_pct,",
  "  ROUND(MEASURE(combined_ratio_net) * 100, 1) AS cr_raw_pct,",
  "  MEASURE(net_premiums_earned) AS net_premiums_earned",
  f"FROM {S}.metric_insurer_lob_annual GROUP BY ALL)",
  "SELECT insurer, line_of_business, lob_code, reference_year, gross_premiums, growth_pct,",
  "  CASE WHEN net_premiums_earned < 1000 THEN NULL ELSE cr_raw_pct END AS cr_pct,",
  "  CASE WHEN net_premiums_earned < 1000 THEN 'No significativo' ELSE '' END AS cr_note",
  "FROM l WHERE gross_premiums > 0", "ORDER BY insurer, gross_premiums DESC")),
 ("ds_quality", "Cifras por estado de validación", q(
  "SELECT entity, template, validation_status, extraction_method, COUNT(*) AS cells",
  f"FROM {S}.bronze_sfcr_cell", "GROUP BY ALL")),
 ("ds_quarantine", "Filas en cuarentena", q(
  f"SELECT 'Informes SFCR' AS source, COUNT(*) AS row_count FROM {S}.quarantine_sfcr_cell",
  f"UNION ALL SELECT 'DGSFP', COUNT(*) FROM {S}.quarantine_dgsfp_insurer",
  f"UNION ALL SELECT 'EIOPA', COUNT(*) FROM {S}.quarantine_eiopa_pce")),
]

def text(name, md, x, y, w, h): return {"widget": {"name": name, "textbox_spec": md}, "position": {"x": x, "y": y, "width": w, "height": h}}
def fmt(): return {"type": "number-plain", "decimalPlaces": {"type": "exact", "places": 1}}
def counter(name, ds, field, title, desc, x, y):
    return {"widget": {"name": name, "queries": [{"name": "main_query", "query": {"datasetName": ds, "disaggregated": True,
        "fields": [{"name": field, "expression": f"`{field}`"}]}}],
        "spec": {"version": 2, "widgetType": "counter", "encodings": {"value": {"fieldName": field, "displayName": title}},
        "frame": {"showTitle": True, "title": title, "showDescription": True, "description": desc}}}, "position": {"x": x, "y": y, "width": 1, "height": 3}}
def bar(name, ds, x_field, y_field, title, desc, x, y, w=2, color=None, xt="Entidad", yt="%", grouped=False, total=False):
    y_name = f"sum({y_field})" if total else y_field
    fields = [{"name": x_field, "expression": f"`{x_field}`"}, {"name": y_name, "expression": f"SUM(`{y_field}`)" if total else f"`{y_field}`"}]
    enc = {"x": {"fieldName": x_field, "scale": {"type": "categorical"}, "displayName": xt, "axis": {"title": xt}},
           "y": {"fieldName": y_name, "scale": {"type": "quantitative"}, "displayName": yt, "axis": {"title": yt}, "format": fmt()},
           "label": {"show": True}}
    if color:
        fields.append({"name": color[0], "expression": f"`{color[0]}`"})
        enc["color"] = {"fieldName": color[0], "scale": {"type": "categorical"}, "displayName": color[1]}
    spec = {"version": 3, "widgetType": "bar", "encodings": enc, "frame": {"showTitle": True, "title": title, "showDescription": True, "description": desc}}
    if grouped: spec["mark"] = {"layout": "group"}
    return {"widget": {"name": name, "queries": [{"name": "main_query", "query": {"datasetName": ds, "disaggregated": not total, "fields": fields}}],
        "spec": spec},
        "position": {"x": x, "y": y, "width": w, "height": 6}}
def col(field, title, kind):
    return {"fieldName": field, "title": title, "type": {"number": "float", "integer": "integer"}.get(kind, "string"), "displayAs": "number" if kind in ("number", "integer") else kind, "visible": True,
            "alignContent": "right" if kind in ("number", "integer") else "left", "order": 100000, "allowSearch": False, "allowHTML": False,
            "booleanValues": ["false", "true"], "highlightLinks": False, "linkOpenInNewTab": True, "preserveWhitespace": False,
            "useMonospaceFont": False, **({"numberFormat": "0.0"} if kind == "number" else {"numberFormat": "0"} if kind == "integer" else {})}
def table(name, ds, cols, title, desc, x, y, w=6, h=8):
    return {"widget": {"name": name, "queries": [{"name": "main_query", "query": {"datasetName": ds, "disaggregated": True,
        "fields": [{"name": c[0], "expression": f"`{c[0]}`"} for c in cols]}}],
        "spec": {"version": 1, "widgetType": "table", "invisibleColumns": [], "allowHTMLByDefault": False, "condensed": True, "itemsPerPage": 25,
        "paginationSize": "default", "withRowNumber": False, "encodings": {"columns": [col(*c) for c in cols]},
        "frame": {"showTitle": True, "title": title, "showDescription": True, "description": desc}}}, "position": {"x": x, "y": y, "width": w, "height": h}}
def filt(name, field, title, datasets, x, y, default=None, multi=False):
    queries = [{"name": f"f_{d}_{field}", "query": {"datasetName": d, "disaggregated": False, "fields": [
        {"name": field, "expression": f"`{field}`"}, {"name": f"{field}_associativity", "expression": "COUNT_IF(`associative_filter_predicate_group`)"}]}} for d in datasets]
    spec = {"version": 2, "widgetType": "filter-multi-select" if multi else "filter-single-select",
            "encodings": {"fields": [{"fieldName": field, "displayName": title, "queryName": f"f_{d}_{field}"} for d in datasets]},
            "frame": {"showTitle": True, "title": title}}
    if default: spec["selection"] = {"defaultSelection": {"values": {"dataType": "STRING", "values": [{"value": default}]}}}
    return {"widget": {"name": name, "queries": queries, "spec": spec}, "position": {"x": x, "y": y, "width": 2, "height": 1}}

p1 = [text("t1", "# Posición frente al mercado\nSeguros de salud y no vida en España. Cada indicador de la entidad se muestra junto a la referencia del mercado con la misma medida. " + NOTE, 0, 0, 6, 2),
      filt("f1y", "reference_year", "Año", ["ds_ins_txt", "ds_mkt_txt", "ds_bar"], 0, 2, YEAR_DEFAULT),
      filt("f1i", "insurer", "Entidad", ["ds_ins_txt"], 2, 2, INSURER_DEFAULT),
      counter("k1", "ds_ins_txt", "growth_txt", "Crecimiento de primas (%)", "Entidad · contabilidad DGSFP", 0, 3),
      counter("k2", "ds_mkt_txt", "growth_txt", "Crecimiento del mercado (%)", "Mercado · contabilidad DGSFP", 1, 3),
      counter("k3", "ds_ins_txt", "sfcr_cr_txt", "Ratio combinado (%)", "Entidad · S.05.01", 2, 3),
      counter("k4", "ds_mkt_txt", "sfcr_cr_txt", "Ratio combinado del mercado (%)", "Mercado · EIOPA, S.05.01", 3, 3),
      counter("k5", "ds_ins_txt", "solvency_txt", "Ratio de solvencia (%)", "Entidad · S.23.01", 4, 3),
      counter("k6", "ds_mkt_txt", "solvency_txt", "Solvencia del mercado (%)", "Mercado · agregado ponderado, DGSFP", 5, 3),
      bar("b1", "ds_bar", "entity", "growth_pct", "Crecimiento de primas de no vida (%)", "Contabilidad DGSFP. Mercado: todas las entidades del libro", 0, 6, color=("entity_type", "Tipo")),
      bar("b2", "ds_bar", "entity", "sfcr_cr_pct", "Ratio combinado neto, total no vida (%)", "S.05.01. Mercado: EIOPA, España. Por debajo de 100 % el negocio técnico gana dinero", 2, 6, color=("entity_type", "Tipo")),
      bar("b3", "ds_bar", "entity", "solvency_pct", "Ratio de solvencia (%)", "Fondos propios admisibles / SCR. Mínimo legal: 100 %. Mercado: agregado ponderado", 4, 6, color=("entity_type", "Tipo")),
      text("n1", "Nota: la mediana de solvencia del mercado incluye muchas mutualidades pequeñas con capital muy alto; por eso la referencia es el agregado ponderado.", 0, 12, 6, 1)]
p2 = [text("t2", "# Detalle por línea de negocio\nPlantilla S.05.01 de cada entidad. La línea 7 es «Incendio y otros daños a los bienes»: no equivale a hogar. " + NOTE, 0, 0, 6, 2),
      filt("f2y", "reference_year", "Año", ["ds_lob"], 0, 2, YEAR_DEFAULT),
      filt("f2i", "insurer", "Entidad", ["ds_lob"], 2, 2, multi=True),
      filt("f2l", "line_of_business", "Línea de negocio", ["ds_lob"], 4, 2, multi=True),
      table("tb2", "ds_lob", [("insurer", "Entidad", "string"), ("line_of_business", "Línea de negocio", "string"), ("gross_premiums", "Primas brutas (miles de €)", "integer"),
            ("growth_pct", "Crecimiento (%)", "number"), ("cr_pct", "Ratio combinado neto (%)", "number"), ("cr_note", "Observación", "string")],
            "Primas, crecimiento y ratio combinado por entidad y línea", "Ratio por línea: (siniestralidad neta + gastos de la línea) / primas imputadas netas. «No significativo»: primas imputadas netas negativas o menores de 1 millón de euros; el cálculo completo sigue en la vista de métricas", 0, 3)]
p3 = [text("t3", "# Evolución 2024-2025\nMisma medida en los dos años para cada entidad. " + NOTE, 0, 0, 6, 2),
      filt("f3p", "perimeter", "Perímetro", ["ds_evo"], 0, 2, multi=True),
      bar("b31", "ds_evo", "insurer", "sfcr_cr_pct", "Ratio combinado neto, S.05.01 (%)", "2024 y 2025. DKV solo 2025: su informe no incluye la comparativa de 2024", 0, 3, w=3, color=("reference_year", "Año"), grouped=True),
      bar("b32", "ds_evo", "insurer", "solvency_pct", "Ratio de solvencia (%)", "2024 y 2025. Mínimo legal: 100 %", 3, 3, w=3, color=("reference_year", "Año"), grouped=True),
      bar("b33", "ds_evo", "insurer", "accounting_cr_pct", "Ratio combinado contable, DGSFP (%)", "2024 y 2025. Medida contable, no se compara con la S.05.01", 0, 9, w=3, color=("reference_year", "Año"), grouped=True)]
p4 = [text("t4", "# Calidad y trazabilidad\nCada cifra de los informes lleva su fuente, página, método de extracción y estado de validación. Las filas que no pasan los controles van a cuarentena y no entran en Gold.", 0, 0, 6, 2),
      bar("b41", "ds_quality", "validation_status", "cells", "Cifras por estado de validación", "passed: pasa los controles; reviewed: corregida tras un control, con nota; unchecked: sin control que la cubra", 0, 2, w=3, xt="Estado", yt="Cifras", total=True),
      bar("b42", "ds_quality", "extraction_method", "cells", "Cifras por método de extracción", "pdf_text: texto del PDF; ocr_model: lectura visual por modelo de IA, validada por controles", 3, 2, w=3, xt="Método", yt="Cifras", total=True),
      table("tb4", "ds_quarantine", [("source", "Fuente", "string"), ("row_count", "Filas en cuarentena", "integer")], "Filas en cuarentena por fuente", "Se revisan antes de la siguiente carga", 0, 8, w=3, h=4)]
for w in p4[1:3]: w["widget"]["spec"]["encodings"]["y"]["format"] = {"type": "number-plain", "decimalPlaces": {"type": "exact", "places": 0}}

pages = [("p1", "Posición frente al mercado", p1), ("p2", "Detalle por línea", p2), ("p3", "Evolución 2024-2025", p3), ("p4", "Calidad y trazabilidad", p4)]
d = {"datasets": [{"name": n, "displayName": dn, "queryLines": ql} for n, dn, ql in DATASETS],
     "pages": [{"name": n, "displayName": dn, "layout": l, "pageType": "PAGE_TYPE_CANVAS"} for n, dn, l in pages],
     "uiSettings": {"theme": {"widgetHeaderAlignment": "LEFT"}}}
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "insurance_benchmark.lvdash.json")
json.dump(d, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("written", out)
