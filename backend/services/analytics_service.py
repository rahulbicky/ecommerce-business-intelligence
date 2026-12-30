"""
backend/services/analytics_service.py
-------------------------------------
Framework-independent business services for all analytics domains.
Uses parameterized SQL queries against materialized warehouse tables (wh_*)
and precomputed ML tables (ml_*), with filter-aware TTL caching.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.core.cache import cache_stats, cached_call
from backend.core.config import PROJECT_ROOT
from backend.core.database import check_database_health, execute_query
from backend.core.exceptions import ResourceNotFoundError
from backend.queries import analytics_queries as q


def get_health_status() -> Dict[str, Any]:
    db_health = check_database_health()
    return {
        "status": "ok" if db_health["connected"] else "degraded",
        "database_connected": db_health["connected"],
        "cache": cache_stats(),
        "warehouse_tables": db_health["warehouse_tables"],
    }


def get_executive_kpis(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    state: Optional[str] = None,
) -> Dict[str, Any]:
    def _compute() -> Dict[str, Any]:
        if start_date is None and end_date is None and state is None:
            rows = execute_query(q.EXECUTIVE_SUMMARY_SQL)
            if rows:
                s = rows[0]
                return {
                    "total_orders": int(s["total_orders"]),
                    "unique_customers": int(s["unique_customers"]),
                    "total_revenue": float(s["total_revenue"]),
                    "aov": float(s["aov"]),
                    "repeat_customers": int(s["repeat_customers"]),
                    "repeat_purchase_rate": float(s["repeat_purchase_rate"]),
                    "on_time_delivery_pct": float(s["on_time_delivery_pct"]),
                    "avg_delivery_days": float(s["avg_delivery_days"]),
                    "filters_applied": {"start_date": None, "end_date": None, "state": None},
                }

        where_clause, params = q.build_order_filters("fo", start_date, end_date, state)
        kpi_rows = execute_query(q.KPI_QUERY_TEMPLATE.format(where_clause=where_clause), params)
        rep_rows = execute_query(q.REPEAT_CUSTOMERS_TEMPLATE.format(where_clause=where_clause), params)
        k = kpi_rows[0] if kpi_rows else {}
        r = rep_rows[0] if rep_rows else {}
        return {
            "total_orders": int(k.get("total_orders") or 0),
            "unique_customers": int(k.get("unique_customers") or 0),
            "total_revenue": float(k.get("total_revenue") or 0.0),
            "aov": float(k.get("aov") or 0.0),
            "repeat_customers": int(r.get("repeat_customers") or 0),
            "repeat_purchase_rate": float(r.get("repeat_purchase_rate") or 0.0),
            "on_time_delivery_pct": float(k.get("on_time_delivery_pct") or 0.0),
            "avg_delivery_days": float(k.get("avg_delivery_days") or 0.0),
            "filters_applied": {
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
                "state": state.upper() if state else None,
            },
        }

    return cached_call("exec_kpis", _compute, start_date=start_date, end_date=end_date, state=state)


def get_monthly_trends(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    state: Optional[str] = None,
) -> List[Dict[str, Any]]:
    def _compute() -> List[Dict[str, Any]]:
        where_clause, params = q.build_order_filters("fo", start_date, end_date, state)
        return execute_query(q.MONTHLY_TRENDS_TEMPLATE.format(where_clause=where_clause), params)

    return cached_call("exec_trends", _compute, start_date=start_date, end_date=end_date, state=state)


def get_top_categories(
    limit: int = 10,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    state: Optional[str] = None,
) -> List[Dict[str, Any]]:
    def _compute() -> List[Dict[str, Any]]:
        if start_date is None and end_date is None and state is None:
            return execute_query(q.CATEGORY_SUMMARY_SQL, {"limit": limit})
        where_clause, params = q.build_order_filters("foi", start_date, end_date, state)
        params["limit"] = limit
        return execute_query(q.TOP_CATEGORIES_TEMPLATE.format(where_clause=where_clause), params)

    return cached_call(
        "exec_top_cats", _compute, limit=limit, start_date=start_date, end_date=end_date, state=state
    )


def get_state_revenue(
    limit: int = 10,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    def _compute() -> List[Dict[str, Any]]:
        where_clause, params = q.build_order_filters("fo", start_date, end_date, None)
        params["limit"] = limit
        return execute_query(q.STATE_REVENUE_TEMPLATE.format(where_clause=where_clause), params)

    return cached_call("exec_states", _compute, limit=limit, start_date=start_date, end_date=end_date)


def get_rfm_segments() -> List[Dict[str, Any]]:
    return cached_call("cust_rfm", lambda: execute_query(q.RFM_SUMMARY_SQL))


def get_ml_segments() -> List[Dict[str, Any]]:
    return cached_call("cust_ml_segments", lambda: execute_query(q.ML_SEGMENTS_SQL))


def get_pca_points(
    limit: int = 500,
    offset: int = 0,
    cluster_id: Optional[int] = None,
) -> Dict[str, Any]:
    def _compute() -> Dict[str, Any]:
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        where_clause = ""
        if cluster_id is not None:
            where_clause = "WHERE cluster_id = :cluster_id"
            params["cluster_id"] = cluster_id
        rows = execute_query(q.PCA_POINTS_TEMPLATE.format(where_clause=where_clause), params)
        return {
            "total_returned": len(rows),
            "limit": limit,
            "offset": offset,
            "points": rows,
        }

    return cached_call("cust_pca", _compute, limit=limit, offset=offset, cluster_id=cluster_id)


def get_cohort_retention(limit: int = 300) -> List[Dict[str, Any]]:
    return cached_call(
        "cust_cohort",
        lambda: execute_query(q.COHORT_RETENTION_SQL, {"limit": limit}),
        limit=limit,
    )


def get_forecast_series(horizon: str = "30d", granularity: str = "daily") -> Dict[str, Any]:
    def _compute() -> Dict[str, Any]:
        series = execute_query(q.FORECAST_SERIES_SQL, {"horizon": horizon, "granularity": granularity})
        cat_fc = execute_query(q.CATEGORY_FORECASTS_SQL)
        return {
            "horizon": horizon,
            "granularity": granularity,
            "historical_notice": (
                "Olist data ends in 2018-10 with a wind-down cliff after 2018-08-24 (forecasting cutoff: 2018-08-22). "
                "Forecasts demonstrate historical post-cutoff continuation, not current market predictions."
            ),
            "series": series,
            "category_forecasts": cat_fc,
        }

    return cached_call("fc_series", _compute, horizon=horizon, granularity=granularity)


def get_forecast_metrics() -> List[Dict[str, Any]]:
    return cached_call("fc_metrics", lambda: execute_query(q.FORECAST_METRICS_SQL))


def get_recommendations(
    level: str = "category",
    source_item: Optional[str] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    def _compute() -> Dict[str, Any]:
        sources_rows = execute_query(q.RECOMMENDATION_SOURCES_SQL, {"level": level})
        sources = [r["source_item"] for r in sources_rows]
        chosen = source_item or (sources[0] if sources else None)
        recs: List[Dict[str, Any]] = []
        if chosen:
            recs = execute_query(
                q.RECOMMENDATIONS_FOR_SOURCE_SQL,
                {"level": level, "source_item": chosen, "limit": limit},
            )
            if not recs and source_item is not None and source_item not in sources:
                raise ResourceNotFoundError(f"Source item '{source_item}' not found for level '{level}'.")
        rules = execute_query(q.TOP_ASSOCIATION_RULES_SQL, {"level": level, "limit": limit})
        return {
            "level": level,
            "source_item": chosen,
            "available_sources": sources,
            "recommendations": recs,
            "top_rules": rules,
            "methodology_note": (
                "Non-personalized order-level FP-Growth association rules with popularity-based fallback. "
                "Only 0.80% of Olist orders span multiple categories, resulting in 0.0% held-out category Hit Rate@5."
            ),
        }

    return cached_call("recs", _compute, level=level, source_item=source_item, limit=limit)


def get_seller_performance(
    limit: int = 10,
    state: Optional[str] = None,
) -> List[Dict[str, Any]]:
    def _compute() -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {"limit": limit}
        where_clause = ""
        if state:
            where_clause = "WHERE seller_state = :state"
            params["state"] = state.upper()
        return execute_query(q.SELLER_SUMMARY_TEMPLATE.format(where_clause=where_clause), params)

    return cached_call("seller_perf", _compute, limit=limit, state=state)


def get_delivery_sla(
    limit: int = 15,
    state: Optional[str] = None,
) -> Dict[str, Any]:
    def _compute() -> Dict[str, Any]:
        payment_methods = execute_query(q.PAYMENT_METHODS_SQL)
        where_clause, params = q.build_order_filters("fo", None, None, state)
        params["limit"] = limit
        delivery_by_state = execute_query(
            q.DELIVERY_SLA_TEMPLATE.format(where_clause=where_clause), params
        )
        return {
            "payment_methods": payment_methods,
            "delivery_by_state": delivery_by_state,
        }

    return cached_call("delivery_sla", _compute, limit=limit, state=state)


def get_model_performance() -> Dict[str, Any]:
    def _load_json(rel_path: str) -> Dict[str, Any]:
        p: Path = PROJECT_ROOT / rel_path
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return {}

    return cached_call(
        "model_perf",
        lambda: {
            "dataset_summary": {
                "name": "Brazilian E-Commerce Public Dataset by Olist",
                "license": "CC BY-NC-SA 4.0",
                "date_range": "2016-09-04 to 2018-10-17",
                "valid_orders": 98207,
                "unique_customers": 94990,
                "total_valid_revenue_brl": 15739137.01,
            },
            "segmentation_metrics": _load_json("reports/ml/metrics/customer_segmentation_metrics.json"),
            "forecasting_metrics": _load_json("reports/ml/metrics/revenue_forecasting_metrics.json"),
            "market_basket_metrics": _load_json("reports/ml/metrics/market_basket_metrics.json"),
        },
    )
