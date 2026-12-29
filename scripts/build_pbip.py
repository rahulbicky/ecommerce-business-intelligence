"""
build_pbip.py
-------------
Generates the Power BI Project (PBIP) in `dashboards/`:
  - dashboards/ecommerce_bi.pbip
  - dashboards/ecommerce_bi.SemanticModel/ (TMDL model, relationships, 22 DAX measures)
  - dashboards/ecommerce_bi.Report/        (PBIR 4-page 16:9 report + Deep Navy/Orange theme)
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
DASH_DIR = ROOT / "dashboards"
SM_DIR = DASH_DIR / "ecommerce_bi.SemanticModel"
RPT_DIR = DASH_DIR / "ecommerce_bi.Report"


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"ecommerce-bi-{seed}"))


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Semantic Model (TMDL)
# ---------------------------------------------------------------------------

MYSQL_TABLES: Dict[str, List[Tuple[str, str]]] = {
    "dim_customers": [
        ("customer_id", "string"),
        ("customer_unique_id", "string"),
        ("customer_zip_code_prefix", "string"),
        ("customer_city", "string"),
        ("customer_state", "string"),
    ],
    "dim_date": [
        ("date_key", "dateTime"),
        ("year_num", "int64"),
        ("quarter_num", "int64"),
        ("month_num", "int64"),
        ("month_name", "string"),
        ("year_month_str", "string"),
        ("day_of_month", "int64"),
        ("day_of_week", "int64"),
        ("day_name", "string"),
        ("is_weekend", "int64"),
    ],
    "dim_products": [
        ("product_id", "string"),
        ("product_category", "string"),
        ("product_name_length", "int64"),
        ("product_description_length", "int64"),
        ("product_photos_qty", "int64"),
        ("product_weight_g", "decimal"),
        ("product_length_cm", "decimal"),
        ("product_height_cm", "decimal"),
        ("product_width_cm", "decimal"),
    ],
    "dim_sellers": [
        ("seller_id", "string"),
        ("seller_zip_code_prefix", "string"),
        ("seller_city", "string"),
        ("seller_state", "string"),
    ],
    "fact_orders": [
        ("order_id", "string"),
        ("customer_id", "string"),
        ("customer_unique_id", "string"),
        ("order_date_key", "dateTime"),
        ("order_status", "string"),
        ("is_valid_order", "int64"),
        ("order_purchase_timestamp", "dateTime"),
        ("order_approved_at", "dateTime"),
        ("delivered_customer_date", "dateTime"),
        ("estimated_delivery_date", "dateTime"),
        ("delivery_days", "int64"),
        ("is_late_delivery", "int64"),
        ("item_count", "int64"),
        ("items_subtotal", "decimal"),
        ("freight_total", "decimal"),
        ("gross_order_value", "decimal"),
        ("total_payment_value", "decimal"),
        ("max_installments", "int64"),
        ("payment_count", "int64"),
        ("primary_payment_type", "string"),
    ],
    "fact_order_items": [
        ("order_id", "string"),
        ("order_item_id", "int64"),
        ("product_id", "string"),
        ("seller_id", "string"),
        ("customer_id", "string"),
        ("customer_unique_id", "string"),
        ("order_date_key", "dateTime"),
        ("order_status", "string"),
        ("is_valid_order", "int64"),
        ("shipping_limit_date", "dateTime"),
        ("price", "decimal"),
        ("freight_value", "decimal"),
        ("item_gross_value", "decimal"),
        ("allocated_payment_value", "decimal"),
    ],
    "payments": [
        ("order_id", "string"),
        ("payment_sequential", "int64"),
        ("payment_type", "string"),
        ("payment_installments", "int64"),
        ("payment_value", "decimal"),
    ],
    "vw_bi_rfm_customers": [
        ("customer_unique_id", "string"),
        ("recency_days", "int64"),
        ("frequency", "int64"),
        ("monetary", "decimal"),
        ("r_score", "int64"),
        ("f_score", "int64"),
        ("m_score", "int64"),
        ("rfm_segment", "string"),
    ],
    "vw_bi_cohort_retention": [
        ("cohort_month", "string"),
        ("cohort_size", "int64"),
        ("months_since_first", "int64"),
        ("active_customers", "int64"),
        ("retention_pct", "decimal"),
    ],
}

MEASURES_TMDL = """table _Measures
\tlineageTag: {table_tag}

\tmeasure 'Total Revenue' = CALCULATE(SUM(fact_orders[total_payment_value]), fact_orders[is_valid_order] = 1)
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m1}

\tmeasure 'Total Orders' = CALCULATE(COUNTROWS(fact_orders), fact_orders[is_valid_order] = 1)
\t\tformatString: #,##0
\t\tlineageTag: {m2}

\tmeasure 'Unique Customers' = CALCULATE(DISTINCTCOUNT(fact_orders[customer_unique_id]), fact_orders[is_valid_order] = 1)
\t\tformatString: #,##0
\t\tlineageTag: {m3}

\tmeasure 'Average Order Value' = DIVIDE([Total Revenue], [Total Orders], 0)
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m4}

\tmeasure 'Total Products Sold' = CALCULATE(COUNTROWS(fact_order_items), fact_order_items[is_valid_order] = 1)
\t\tformatString: #,##0
\t\tlineageTag: {m5}

\tmeasure 'Total Sellers' = CALCULATE(DISTINCTCOUNT(fact_order_items[seller_id]), fact_order_items[is_valid_order] = 1)
\t\tformatString: #,##0
\t\tlineageTag: {m6}

\tmeasure 'Monthly Revenue' = [Total Revenue]
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m7}

\tmeasure 'Monthly Orders' = [Total Orders]
\t\tformatString: #,##0
\t\tlineageTag: {m8}

\tmeasure 'MoM Revenue Growth' =
\t\t\tVAR PrevMonthRev = CALCULATE([Total Revenue], DATEADD(dim_date[date_key], -1, MONTH))
\t\t\tRETURN DIVIDE([Total Revenue] - PrevMonthRev, PrevMonthRev, BLANK())
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m9}

\tmeasure 'Equivalent-Period YoY Revenue Growth' =
\t\t\tVAR SelectedMaxDate = MAX(dim_date[date_key])
\t\t\tVAR TargetYear = YEAR(SelectedMaxDate)
\t\t\tVAR PrevYear = TargetYear - 1
\t\t\tVAR CutoffMonth = MONTH(SelectedMaxDate)
\t\t\tVAR CutoffDay = DAY(SelectedMaxDate)
\t\t\tVAR CurrYearRev =
\t\t\t    CALCULATE(
\t\t\t        [Total Revenue],
\t\t\t        FILTER(
\t\t\t            ALL(dim_date),
\t\t\t            dim_date[year_num] = TargetYear
\t\t\t                && dim_date[date_key] <= DATE(TargetYear, CutoffMonth, CutoffDay)
\t\t\t        )
\t\t\t    )
\t\t\tVAR PrevYearRev =
\t\t\t    CALCULATE(
\t\t\t        [Total Revenue],
\t\t\t        FILTER(
\t\t\t            ALL(dim_date),
\t\t\t            dim_date[year_num] = PrevYear
\t\t\t                && dim_date[date_key] <= DATE(PrevYear, CutoffMonth, CutoffDay)
\t\t\t        )
\t\t\t    )
\t\t\tRETURN DIVIDE(CurrYearRev - PrevYearRev, PrevYearRev, BLANK())
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m10}

\tmeasure 'Repeat Customers' = COUNTROWS(FILTER(VALUES(fact_orders[customer_unique_id]), CALCULATE([Total Orders]) > 1))
\t\tformatString: #,##0
\t\tlineageTag: {m11}

\tmeasure 'Repeat Purchase Rate' = DIVIDE([Repeat Customers], [Unique Customers], 0)
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m12}

\tmeasure 'Customer Lifetime Value' = DIVIDE([Total Revenue], [Unique Customers], 0)
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m13}

\tmeasure 'Customer Retention Rate' = DIVIDE(AVERAGE(vw_bi_cohort_retention[retention_pct]), 100, 0)
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m14}

\tmeasure 'Installment Order Percentage' =
\t\t\tDIVIDE(
\t\t\t    CALCULATE(COUNTROWS(fact_orders), fact_orders[is_valid_order] = 1, fact_orders[max_installments] > 1),
\t\t\t    CALCULATE(COUNTROWS(fact_orders), fact_orders[is_valid_order] = 1, fact_orders[payment_count] > 0),
\t\t\t    0
\t\t\t)
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m15}

\tmeasure 'Average Delivery Days' = CALCULATE(AVERAGE(fact_orders[delivery_days]), fact_orders[is_valid_order] = 1, NOT(ISBLANK(fact_orders[delivery_days])))
\t\tformatString: 0.00
\t\tlineageTag: {m16}

\tmeasure 'Late Delivery Rate' =
\t\t\tDIVIDE(
\t\t\t    CALCULATE(SUM(fact_orders[is_late_delivery]), fact_orders[is_valid_order] = 1, NOT(ISBLANK(fact_orders[delivery_days]))),
\t\t\t    CALCULATE(COUNTROWS(fact_orders), fact_orders[is_valid_order] = 1, NOT(ISBLANK(fact_orders[delivery_days]))),
\t\t\t    0
\t\t\t)
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m17}

\tmeasure 'On-Time Delivery Rate' = 1 - [Late Delivery Rate]
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m18}

\tmeasure 'Allocated Item Revenue' = CALCULATE(SUM(fact_order_items[allocated_payment_value]), fact_order_items[is_valid_order] = 1)
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m19}

\tmeasure 'Revenue by Product Category' = [Allocated Item Revenue]
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m20}

\tmeasure 'Revenue by Seller' = [Allocated Item Revenue]
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m21}

\tmeasure 'Revenue by Payment Method' = CALCULATE(SUM(payments[payment_value]), fact_orders[is_valid_order] = 1)
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m22}

\tmeasure 'RFM Customers' = DISTINCTCOUNT(vw_bi_rfm_customers[customer_unique_id])
\t\tformatString: #,##0
\t\tlineageTag: {m23}

\tmeasure 'Cohort Retention %' = DIVIDE(AVERAGE(vw_bi_cohort_retention[retention_pct]), 100, 0)
\t\tformatString: 0.00%;-0.00%;0.00%
\t\tlineageTag: {m24}

\tmeasure 'Total Freight' = CALCULATE(SUM(fact_order_items[freight_value]), fact_order_items[is_valid_order] = 1)
\t\tformatString: "R$"#,##0.00;-"R$"#,##0.00;"R$"#,##0.00
\t\tlineageTag: {m25}

\tpartition _Measures = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("i44FAA==", BinaryEncoding.Base64), Compression.Deflate)), let _t = ((type nullable text) meta [Serialized.Text = true]) in type table [Column1 = _t]),
\t\t\t\t    #"Removed Columns" = Table.RemoveColumns(Source,{{"Column1"}})
\t\t\t\tin
\t\t\t\t    #"Removed Columns"
"""


def build_table_tmdl(table_name: str, cols: List[Tuple[str, str]]) -> str:
    lines = [f"table {table_name}", f"\tlineageTag: {det_uuid(f'tbl-{table_name}')}", ""]
    if table_name == "dim_date":
        lines.append("\tdataCategory: Time\n")
    for col_name, dtype in cols:
        lines.append(f"\tcolumn {col_name}")
        lines.append(f"\t\tdataType: {dtype}")
        if table_name == "dim_date" and col_name == "date_key":
            lines.append("\t\tisKey")
            lines.append("\t\tformatString: Short Date")
        elif dtype == "decimal":
            lines.append("\t\tformatString: #,##0.00")
        elif dtype == "int64":
            lines.append("\t\tformatString: 0")
        lines.append(f"\t\tlineageTag: {det_uuid(f'col-{table_name}-{col_name}')}")
        lines.append("\t\tsummarizeBy: none")
        lines.append(f"\t\tsourceColumn: {col_name}")
        lines.append("")
    lines.extend([
        f"\tpartition {table_name} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Source = MySQL.Database("localhost:3306", "ecommerce", [Query="SELECT * FROM {table_name}"])',
        "\t\t\t\tin",
        "\t\t\t\t    Source",
    ])
    return "\n".join(lines)


def build_semantic_model() -> None:
    write_json(
        SM_DIR / ".platform",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": "SemanticModel", "displayName": "ecommerce_bi"},
            "config": {"version": "2.0", "logicalId": det_uuid("sm-logical")},
        },
    )
    write_json(
        SM_DIR / "definition.pbism",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "4.2",
            "settings": {},
        },
    )
    write_text(SM_DIR / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1567")

    refs = "\n".join(f"ref table {t}" for t in ["_Measures", *MYSQL_TABLES.keys()])
    write_text(
        SM_DIR / "definition" / "model.tmdl",
        f"""model Model
\tculture: en-US
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tsourceQueryCulture: en-US
\tdataAccessOptions
\t\tlegacyRedirects
\t\treturnErrorValuesAsNull

\tannotation __PBI_TimeIntelligenceEnabled = 0

{refs}

ref cultureInfo en-US""",
    )
    write_text(SM_DIR / "definition" / "cultures" / "en-US.tmdl", "cultureInfo en-US")

    rels = [
        ("fact_orders", "order_date_key", "dim_date", "date_key", True),
        ("fact_orders", "customer_id", "dim_customers", "customer_id", True),
        ("fact_order_items", "product_id", "dim_products", "product_id", True),
        ("fact_order_items", "seller_id", "dim_sellers", "seller_id", True),
        ("fact_order_items", "order_date_key", "dim_date", "date_key", True),
        ("fact_order_items", "customer_id", "dim_customers", "customer_id", True),
        ("payments", "order_id", "fact_orders", "order_id", True),
    ]
    rel_lines: List[str] = []
    for ft, fc, tt, tc, active in rels:
        rid = det_uuid(f"rel-{ft}.{fc}-{tt}.{tc}")
        rel_lines.append(f"relationship {rid}")
        rel_lines.append(f"\tfromColumn: {ft}.{fc}")
        rel_lines.append(f"\ttoColumn: {tt}.{tc}")
        if not active:
            rel_lines.append("\tisActive: false")
        rel_lines.append("")
    write_text(SM_DIR / "definition" / "relationships.tmdl", "\n".join(rel_lines))

    tables_dir = SM_DIR / "definition" / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    for orphan in tables_dir.glob("LocalDateTable_*.tmdl"):
        orphan.unlink()
    for orphan in tables_dir.glob("DateTableTemplate_*.tmdl"):
        orphan.unlink()

    measure_tags = {f"m{i}": det_uuid(f"measure-{i}") for i in range(1, 26)}
    write_text(
        tables_dir / "_Measures.tmdl",
        MEASURES_TMDL.format(table_tag=det_uuid("tbl-_Measures"), **measure_tags),
    )
    for tname, cols in MYSQL_TABLES.items():
        write_text(tables_dir / f"{tname}.tmdl", build_table_tmdl(tname, cols))


# ---------------------------------------------------------------------------
# 2. Report (PBIR) — 4 Pages, 16:9 (1280x720)
# ---------------------------------------------------------------------------

def col_field(table: str, col: str) -> Dict[str, Any]:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def meas_field(measure: str) -> Dict[str, Any]:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": measure}}


def make_title_obj(text: str) -> Dict[str, Any]:
    return {
        "title": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{text}'"}}},
                }
            }
        ]
    }


def make_card(vid: str, x: int, y: int, w: int, h: int, title: str, measure: str, exact_units: bool = False) -> Dict[str, Any]:
    objs: Dict[str, Any] = make_title_obj(title)
    if exact_units:
        objs["labels"] = [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}}}}]
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 1000, "height": h, "width": w},
        "visual": {
            "visualType": "card",
            "query": {
                "queryState": {
                    "Values": {"projections": [{"field": meas_field(measure), "queryRef": f"_Measures.{measure}", "active": True}]}
                }
            },
            "objects": objs,
        },
    }


def make_xy_chart(
    vid: str, vtype: str, x: int, y: int, w: int, h: int, title: str,
    cat_table: str, cat_col: str, measures: List[str],
    sort_by_cat_asc: bool = False
) -> Dict[str, Any]:
    val_proj = [{"field": meas_field(m), "queryRef": f"_Measures.{m}", "active": True} for m in measures]
    sort_field = col_field(cat_table, cat_col) if sort_by_cat_asc else meas_field(measures[0])
    sort_dir = "Ascending" if sort_by_cat_asc else "Descending"
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 2000, "height": h, "width": w},
        "visual": {
            "visualType": vtype,
            "query": {
                "queryState": {
                    "Category": {"projections": [{"field": col_field(cat_table, cat_col), "queryRef": f"{cat_table}.{cat_col}", "active": True}]},
                    "Y": {"projections": val_proj},
                },
                "sortDefinition": {"sort": [{"field": sort_field, "direction": sort_dir}]},
            },
            "objects": make_title_obj(title),
        },
    }


def make_slicer(vid: str, x: int, y: int, w: int, h: int, title: str, table: str, col: str) -> Dict[str, Any]:
    objs = make_title_obj(title)
    objs["data"] = [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}]
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 3000, "height": h, "width": w},
        "visual": {
            "visualType": "slicer",
            "query": {
                "queryState": {
                    "Values": {"projections": [{"field": col_field(table, col), "queryRef": f"{table}.{col}", "active": True}]}
                }
            },
            "objects": objs,
        },
    }


def make_heading(vid: str, x: int, y: int, w: int, h: int, title: str) -> Dict[str, Any]:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 4500, "height": h, "width": w},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": title,
                                            "textStyle": {
                                                "fontWeight": "bold",
                                                "fontFamily": "Segoe UI",
                                                "fontSize": "13pt",
                                                "color": "#FFFFFF",
                                            },
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                ]
            },
        },
    }


def make_table_visual(vid: str, x: int, y: int, w: int, h: int, title: str, fields: List[Tuple[str, str, bool]]) -> Dict[str, Any]:
    projs = []
    for t, name, is_m in fields:
        projs.append({"field": meas_field(name) if is_m else col_field(t, name), "queryRef": f"{t}.{name}", "active": True})
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 2000, "height": h, "width": w},
        "visual": {
            "visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projs}}},
            "objects": make_title_obj(title),
        },
    }


def make_matrix(vid: str, x: int, y: int, w: int, h: int, title: str, row_t: str, row_c: str, col_t: str, col_c: str, val_measure: str) -> Dict[str, Any]:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 2000, "height": h, "width": w},
        "visual": {
            "visualType": "pivotTable",
            "query": {
                "queryState": {
                    "Rows": {"projections": [{"field": col_field(row_t, row_c), "queryRef": f"{row_t}.{row_c}", "active": True}]},
                    "Columns": {"projections": [{"field": col_field(col_t, col_c), "queryRef": f"{col_t}.{col_c}", "active": True}]},
                    "Values": {"projections": [{"field": meas_field(val_measure), "queryRef": f"_Measures.{val_measure}", "active": True}]},
                },
                "sortDefinition": {"sort": [{"field": col_field(row_t, row_c), "direction": "Ascending"}]},
            },
            "objects": make_title_obj(title),
        },
    }


def make_page_navigator(vid: str, x: int, y: int, w: int, h: int) -> Dict[str, Any]:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.5.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 4000, "height": h, "width": w},
        "visual": {
            "visualType": "pageNavigator",
        },
    }


def build_report() -> None:
    write_json(
        RPT_DIR / ".platform",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": "Report", "displayName": "ecommerce_bi"},
            "config": {"version": "2.0", "logicalId": det_uuid("rpt-logical")},
        },
    )
    write_json(
        RPT_DIR / "definition.pbir",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../ecommerce_bi.SemanticModel"}},
        },
    )
    write_json(
        RPT_DIR / "definition" / "version.json",
        {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
    )

    # Copy theme.json into RegisteredResources
    theme_src = DASH_DIR / "theme.json"
    theme_dst = RPT_DIR / "StaticResources" / "RegisteredResources" / "theme.json"
    theme_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(theme_src, theme_dst)

    write_json(
        RPT_DIR / "definition" / "report.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/1.3.0/schema.json",
            "themeCollection": {
                "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.59", "type": "SharedResources"},
                "customTheme": {"name": "theme.json", "reportVersionAtImport": "5.59", "type": "RegisteredResources"},
            },
            "layoutOptimization": "None",
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [{"name": "theme.json", "path": "theme.json", "type": "CustomTheme"}],
                }
            ],
            "settings": {"useStylableVisualContainerHeader": True},
        },
    )

    pages_meta = [
        ("p1_exec", "Executive Overview"),
        ("p2_cust", "Customer Analytics"),
        ("p3_prod", "Product & Seller Analytics"),
        ("p4_pay", "Payment & Delivery Analytics"),
    ]
    write_json(
        RPT_DIR / "definition" / "pages" / "pages.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
            "pageOrder": [p[0] for p in pages_meta],
            "activePageName": "p1_exec",
        },
    )

    def add_nav_bar(page_id: str, page_title: str, visuals: List[Dict[str, Any]]) -> None:
        visuals.append(make_heading(f"{page_id}_hdr", 20, 4, 875, 36, f"E-Commerce Intelligence Platform  |  {page_title}"))
        visuals.append(make_page_navigator(f"{page_id}_nav", 20, 42, 875, 36))

    # Page 1: Executive Overview
    p1_visuals = [
        make_slicer("p1_slicer_yr", 910, 10, 165, 70, "Purchase Year", "dim_date", "year_num"),
        make_slicer("p1_slicer_st", 1085, 10, 175, 70, "Customer State", "dim_customers", "customer_state"),
        make_card("p1_kpi_rev", 20, 92, 236, 98, "Total Revenue", "Total Revenue"),
        make_card("p1_kpi_ord", 270, 92, 236, 98, "Total Valid Orders", "Total Orders", exact_units=True),
        make_card("p1_kpi_cust", 520, 92, 236, 98, "Unique Customers", "Unique Customers", exact_units=True),
        make_card("p1_kpi_aov", 770, 92, 236, 98, "Average Order Value", "Average Order Value"),
        make_card("p1_kpi_yoy", 1020, 92, 240, 98, "YoY Revenue Growth", "Equivalent-Period YoY Revenue Growth"),
        make_xy_chart("p1_ch_mrev", "lineChart", 20, 204, 610, 240, "Monthly Revenue Trend", "dim_date", "year_month_str", ["Monthly Revenue"], sort_by_cat_asc=True),
        make_xy_chart("p1_ch_mord", "clusteredColumnChart", 650, 204, 610, 240, "Monthly Order Volume", "dim_date", "year_month_str", ["Monthly Orders"], sort_by_cat_asc=True),
        make_xy_chart("p1_ch_cat", "barChart", 20, 458, 610, 246, "Revenue by Product Category", "dim_products", "product_category", ["Revenue by Product Category"]),
        make_xy_chart("p1_ch_state", "barChart", 650, 458, 610, 246, "Revenue by Customer State", "dim_customers", "customer_state", ["Total Revenue"]),
    ]
    add_nav_bar("p1_exec", "Executive Overview", p1_visuals)

    # Page 2: Customer Analytics
    p2_visuals = [
        make_slicer("p2_slicer_seg", 910, 10, 170, 70, "Customer Segment", "vw_bi_rfm_customers", "rfm_segment"),
        make_slicer("p2_slicer_st", 1090, 10, 170, 70, "Customer State", "dim_customers", "customer_state"),
        make_card("p2_kpi_rep", 20, 92, 295, 98, "Repeat Customers", "Repeat Customers", exact_units=True),
        make_card("p2_kpi_rpr", 335, 92, 295, 98, "Repeat Purchase Rate", "Repeat Purchase Rate"),
        make_card("p2_kpi_clv", 650, 92, 295, 98, "Historical Avg Spend", "Customer Lifetime Value"),
        make_card("p2_kpi_ret", 965, 92, 295, 98, "Customer Retention Rate", "Customer Retention Rate"),
        make_xy_chart("p2_ch_rfm", "barChart", 20, 204, 580, 240, "Customer Segmentation", "vw_bi_rfm_customers", "rfm_segment", ["RFM Customers"]),
        make_xy_chart("p2_ch_state", "barChart", 620, 204, 640, 240, "Unique Customers by State", "dim_customers", "customer_state", ["Unique Customers"]),
        make_matrix("p2_mat_coh", 20, 458, 760, 246, "Customer Cohort Retention", "vw_bi_cohort_retention", "cohort_month", "vw_bi_cohort_retention", "months_since_first", "Cohort Retention %"),
        make_table_visual("p2_tbl_top", 800, 458, 460, 246, "Customer Purchasing Behaviour", [("vw_bi_rfm_customers", "customer_unique_id", False), ("vw_bi_rfm_customers", "frequency", False), ("vw_bi_rfm_customers", "monetary", False), ("vw_bi_rfm_customers", "rfm_segment", False)]),
    ]
    add_nav_bar("p2_cust", "Customer Analytics", p2_visuals)

    # Page 3: Product & Seller Analytics
    p3_visuals = [
        make_slicer("p3_slicer_cat", 910, 10, 175, 70, "Product Category", "dim_products", "product_category"),
        make_slicer("p3_slicer_sel", 1095, 10, 165, 70, "Seller State", "dim_sellers", "seller_state"),
        make_card("p3_kpi_itemrev", 20, 92, 400, 98, "Allocated Item Revenue", "Allocated Item Revenue"),
        make_card("p3_kpi_units", 440, 92, 400, 98, "Total Valid Items Sold", "Total Products Sold", exact_units=True),
        make_card("p3_kpi_sellers", 860, 92, 400, 98, "Active Sellers", "Total Sellers", exact_units=True),
        make_xy_chart("p3_ch_cat", "barChart", 20, 204, 610, 240, "Revenue by Product Category", "dim_products", "product_category", ["Revenue by Product Category"]),
        make_xy_chart("p3_ch_sel", "barChart", 650, 204, 610, 240, "Revenue by Seller", "dim_sellers", "seller_id", ["Revenue by Seller"]),
        make_xy_chart("p3_ch_units", "clusteredColumnChart", 20, 458, 610, 246, "Product Sales Volume", "dim_products", "product_category", ["Total Products Sold"]),
        make_table_visual("p3_tbl_freight", 650, 458, 610, 246, "Category Revenue & Freight Summary", [("dim_products", "product_category", False), ("_Measures", "Allocated Item Revenue", True), ("_Measures", "Total Products Sold", True), ("_Measures", "Total Freight", True)]),
    ]
    add_nav_bar("p3_prod", "Product & Seller Analytics", p3_visuals)

    # Page 4: Payment & Delivery Analytics
    p4_visuals = [
        make_slicer("p4_slicer_pay", 910, 10, 170, 70, "Payment Method", "payments", "payment_type"),
        make_slicer("p4_slicer_st", 1090, 10, 170, 70, "Customer State", "dim_customers", "customer_state"),
        make_card("p4_kpi_inst", 20, 92, 295, 98, "Installment Order %", "Installment Order Percentage"),
        make_card("p4_kpi_avgd", 335, 92, 295, 98, "Avg Delivery Days", "Average Delivery Days"),
        make_card("p4_kpi_late", 650, 92, 295, 98, "Late Delivery Rate", "Late Delivery Rate"),
        make_card("p4_kpi_ontime", 965, 92, 295, 98, "On-Time Delivery Rate", "On-Time Delivery Rate"),
        make_xy_chart("p4_ch_paytype", "donutChart", 20, 204, 580, 240, "Revenue by Payment Method", "payments", "payment_type", ["Revenue by Payment Method"]),
        make_xy_chart("p4_ch_inst", "clusteredColumnChart", 620, 204, 640, 240, "Orders by Installment Count", "fact_orders", "max_installments", ["Total Orders"], sort_by_cat_asc=True),
        make_xy_chart("p4_ch_del_st", "barChart", 20, 458, 610, 246, "Late Delivery Rate by State", "dim_customers", "customer_state", ["Late Delivery Rate"]),
        make_xy_chart("p4_ch_del_tr", "lineChart", 650, 458, 610, 246, "Average Delivery Time", "dim_date", "year_month_str", ["Average Delivery Days"], sort_by_cat_asc=True),
    ]
    add_nav_bar("p4_pay", "Payment & Delivery Analytics", p4_visuals)

    page_map = {
        "p1_exec": ("Executive Overview", p1_visuals),
        "p2_cust": ("Customer Analytics", p2_visuals),
        "p3_prod": ("Product & Seller Analytics", p3_visuals),
        "p4_pay": ("Payment & Delivery Analytics", p4_visuals),
    }

    for pid, (pname, visuals) in page_map.items():
        pdir = RPT_DIR / "definition" / "pages" / pid
        write_json(
            pdir / "page.json",
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.2.0/schema.json",
                "name": pid,
                "displayName": pname,
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
            },
        )
        for v in visuals:
            write_json(pdir / "visuals" / v["name"] / "visual.json", v)


def main() -> None:
    write_json(
        DASH_DIR / "ecommerce_bi.pbip",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": "ecommerce_bi.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    build_semantic_model()
    build_report()
    print("Generated PBIP project at:", DASH_DIR / "ecommerce_bi.pbip")


if __name__ == "__main__":
    main()
