"""
ai/tools.py
-----------
Read-only MySQL execution tool (with SQLGlot validation + execution timeout)
and ML artifact/table retrieval tools.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from ai.config import SQL_TIMEOUT_MS, get_readonly_mysql_connection
from ai.sql_validator import validate_and_sanitize_sql


def _serialize_val(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return val


def execute_readonly_sql(
    raw_sql: str,
    conn: Optional[Any] = None,
) -> Tuple[bool, List[Dict[str, Any]], List[str], List[str], Optional[str], Optional[str]]:
    """
    Validate and execute a read-only SQL query.
    Returns: (ok, rows, columns, tables_used, validated_sql, error)
    """
    val = validate_and_sanitize_sql(raw_sql)
    if not val.is_valid or not val.validated_sql:
        return False, [], [], [], None, val.error

    own_conn = conn is None
    if own_conn:
        try:
            conn = get_readonly_mysql_connection()
        except Exception as exc:
            return False, [], [], val.tables_used, val.validated_sql, str(exc)

    cur = conn.cursor()
    try:
        try:
            cur.execute(f"SET SESSION max_execution_time = {int(SQL_TIMEOUT_MS)}")
        except Exception:
            pass
        cur.execute(val.validated_sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        raw_rows = cur.fetchall()
        rows = [
            {col: _serialize_val(v) for col, v in zip(cols, r)}
            for r in raw_rows
        ]
        return True, rows, cols, val.tables_used, val.validated_sql, None
    except Exception as exc:
        return False, [], [], val.tables_used, val.validated_sql, f"SQL execution error: {exc}"
    finally:
        cur.close()
        if own_conn and conn is not None:
            conn.close()


def fetch_ml_results(topic: str = "all", conn: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieve precomputed ML results from MySQL ML tables."""
    queries = {
        "segmentation": "SELECT cluster_id, segment_label, customer_count, customer_share_pct, avg_recency_days, avg_frequency, avg_monetary, total_revenue, recommendation FROM ml_customer_segment_summary ORDER BY customer_count DESC LIMIT 20",
        "forecast_metrics": "SELECT model_name, granularity, mae, rmse, wape, smape, is_best, train_start, train_end, test_start, test_end FROM ml_forecast_metrics ORDER BY rmse ASC LIMIT 20",
        "forecast_30d": "SELECT forecast_date, model_name, predicted_revenue, lower_ci, upper_ci FROM ml_revenue_forecasts WHERE horizon_label = '30d' AND granularity = 'daily' ORDER BY forecast_date ASC LIMIT 30",
        "category_forecasts": "SELECT product_category, ROUND(SUM(predicted_revenue), 2) AS forecast_30d_revenue FROM ml_category_forecasts GROUP BY product_category ORDER BY forecast_30d_revenue DESC LIMIT 10",
        "association_rules": "SELECT level, antecedents, consequents, support, confidence, lift FROM ml_association_rules ORDER BY lift DESC LIMIT 15",
        "recommendations": "SELECT level, source_item, recommended_item, rank_order, score_type, support, confidence, lift FROM ml_product_recommendations WHERE score_type = 'association_rule' ORDER BY lift DESC LIMIT 15",
    }

    if topic == "segmentation":
        keys = ["segmentation"]
    elif topic == "forecast":
        keys = ["forecast_metrics", "forecast_30d", "category_forecasts"]
    elif topic == "recommendations":
        keys = ["association_rules", "recommendations"]
    else:
        keys = list(queries.keys())

    own_conn = conn is None
    if own_conn:
        conn = get_readonly_mysql_connection()

    out: Dict[str, Any] = {}
    try:
        for k in keys:
            ok, rows, _, _, _, err = execute_readonly_sql(queries[k], conn=conn)
            out[k] = rows if ok else {"error": err}
    finally:
        if own_conn and conn is not None:
            conn.close()
    return out
