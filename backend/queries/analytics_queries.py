"""
backend/queries/analytics_queries.py
------------------------------------
All SQL queries are strictly parameterized (:param) and target the indexed
materialized warehouse tables (wh_*) and precomputed ML tables (ml_*).
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Tuple


def build_order_filters(
    alias: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    state: Optional[str] = None,
    cust_alias: str = "c",
) -> Tuple[str, Dict[str, Any]]:
    """Build safe parameterized WHERE clauses for order-level queries."""
    clauses: List[str] = [f"{alias}.is_valid_order = 1"]
    params: Dict[str, Any] = {}
    if start_date is not None:
        clauses.append(f"{alias}.order_date_key >= :start_date")
        params["start_date"] = start_date.isoformat()
    if end_date is not None:
        clauses.append(f"{alias}.order_date_key <= :end_date")
        params["end_date"] = end_date.isoformat()
    if state is not None:
        clauses.append(f"{cust_alias}.customer_state = :state")
        params["state"] = state.upper()
    return " AND ".join(clauses), params


EXECUTIVE_SUMMARY_SQL = """
SELECT
    total_orders,
    unique_customers,
    total_revenue,
    aov,
    repeat_customers,
    repeat_purchase_rate,
    on_time_delivery_pct,
    avg_delivery_days
FROM wh_agg_executive_summary
WHERE summary_id = 1
"""

CATEGORY_SUMMARY_SQL = """
SELECT product_category, revenue, orders, items_sold
FROM wh_agg_category_summary
ORDER BY revenue DESC
LIMIT :limit
"""

SELLER_SUMMARY_TEMPLATE = """
SELECT seller_id, seller_state, orders, items_sold, revenue, freight
FROM wh_agg_seller_summary
{where_clause}
ORDER BY revenue DESC
LIMIT :limit
"""

KPI_QUERY_TEMPLATE = """
SELECT
    COUNT(*) AS total_orders,
    COUNT(DISTINCT fo.customer_unique_id) AS unique_customers,
    ROUND(COALESCE(SUM(fo.total_payment_value), 0), 2) AS total_revenue,
    ROUND(COALESCE(AVG(fo.total_payment_value), 0), 2) AS aov,
    ROUND(
        (1 - (
            SUM(CASE WHEN fo.delivery_days IS NOT NULL THEN fo.is_late_delivery ELSE 0 END)
            / NULLIF(SUM(CASE WHEN fo.delivery_days IS NOT NULL THEN 1 ELSE 0 END), 0)
        )) * 100,
        2
    ) AS on_time_delivery_pct,
    ROUND(COALESCE(AVG(CASE WHEN fo.delivery_days IS NOT NULL THEN fo.delivery_days END), 0), 2) AS avg_delivery_days
FROM wh_fact_orders fo
JOIN wh_dim_customers c ON fo.customer_id = c.customer_id
WHERE {where_clause}
"""

REPEAT_CUSTOMERS_TEMPLATE = """
WITH cust_orders AS (
    SELECT fo.customer_unique_id, COUNT(DISTINCT fo.order_id) AS order_cnt
    FROM wh_fact_orders fo
    JOIN wh_dim_customers c ON fo.customer_id = c.customer_id
    WHERE {where_clause}
    GROUP BY fo.customer_unique_id
)
SELECT
    COALESCE(SUM(CASE WHEN order_cnt > 1 THEN 1 ELSE 0 END), 0) AS repeat_customers,
    ROUND(COALESCE((SUM(CASE WHEN order_cnt > 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)) * 100, 0), 2) AS repeat_purchase_rate
FROM cust_orders
"""

MONTHLY_TRENDS_TEMPLATE = """
SELECT
    d.year_month_str,
    ROUND(SUM(fo.total_payment_value), 2) AS revenue,
    COUNT(DISTINCT fo.order_id) AS orders
FROM wh_fact_orders fo
JOIN wh_dim_date d ON fo.order_date_key = d.date_key
JOIN wh_dim_customers c ON fo.customer_id = c.customer_id
WHERE {where_clause}
GROUP BY d.year_month_str
ORDER BY d.year_month_str ASC
"""

TOP_CATEGORIES_TEMPLATE = """
SELECT
    p.product_category,
    ROUND(SUM(foi.allocated_payment_value), 2) AS revenue,
    COUNT(DISTINCT foi.order_id) AS orders,
    COUNT(*) AS items_sold
FROM wh_fact_order_items foi
JOIN wh_dim_products p ON foi.product_id = p.product_id
JOIN wh_dim_customers c ON foi.customer_id = c.customer_id
WHERE {where_clause}
GROUP BY p.product_category
ORDER BY revenue DESC
LIMIT :limit
"""

STATE_REVENUE_TEMPLATE = """
SELECT
    c.customer_state,
    ROUND(SUM(fo.total_payment_value), 2) AS revenue,
    COUNT(DISTINCT fo.order_id) AS orders,
    COUNT(DISTINCT fo.customer_unique_id) AS unique_customers
FROM wh_fact_orders fo
JOIN wh_dim_customers c ON fo.customer_id = c.customer_id
WHERE {where_clause}
GROUP BY c.customer_state
ORDER BY revenue DESC
LIMIT :limit
"""

RFM_SUMMARY_SQL = """
SELECT
    rfm_segment,
    COUNT(*) AS customers,
    ROUND(AVG(recency_days), 2) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_frequency,
    ROUND(AVG(monetary), 2) AS avg_spend,
    ROUND(SUM(monetary), 2) AS total_revenue
FROM wh_rfm_customers
GROUP BY rfm_segment
ORDER BY customers DESC
"""

ML_SEGMENTS_SQL = """
SELECT
    cluster_id,
    segment_label,
    customer_count,
    customer_share_pct,
    avg_recency_days,
    avg_frequency,
    avg_monetary,
    total_revenue,
    recommendation
FROM ml_customer_segment_summary
ORDER BY customer_count DESC
"""

PCA_POINTS_TEMPLATE = """
SELECT
    cluster_id,
    segment_label,
    pca_1,
    pca_2,
    recency_days,
    frequency,
    monetary
FROM ml_customer_segments
{where_clause}
ORDER BY cluster_id, monetary DESC
LIMIT :limit OFFSET :offset
"""

COHORT_RETENTION_SQL = """
SELECT
    cohort_month,
    cohort_size,
    months_since_first,
    active_customers,
    retention_pct
FROM wh_cohort_retention
ORDER BY cohort_month ASC, months_since_first ASC
LIMIT :limit
"""

FORECAST_SERIES_SQL = """
SELECT
    forecast_date,
    model_name,
    predicted_revenue,
    lower_ci,
    upper_ci
FROM ml_revenue_forecasts
WHERE horizon_label = :horizon AND granularity = :granularity
ORDER BY forecast_date ASC
"""

CATEGORY_FORECASTS_SQL = """
SELECT
    product_category,
    ROUND(SUM(predicted_revenue), 2) AS forecast_30d_revenue
FROM ml_category_forecasts
GROUP BY product_category
ORDER BY forecast_30d_revenue DESC
"""

FORECAST_METRICS_SQL = """
SELECT
    model_name,
    granularity,
    mae,
    rmse,
    mape,
    wape,
    smape,
    is_best,
    train_start,
    train_end,
    test_start,
    test_end
FROM ml_forecast_metrics
ORDER BY rmse ASC
"""

RECOMMENDATION_SOURCES_SQL = """
SELECT DISTINCT source_item
FROM ml_product_recommendations
WHERE level = :level
ORDER BY source_item ASC
LIMIT 200
"""

RECOMMENDATIONS_FOR_SOURCE_SQL = """
SELECT
    rank_order,
    recommended_item,
    score_type,
    support,
    confidence,
    lift
FROM ml_product_recommendations
WHERE level = :level AND source_item = :source_item
ORDER BY rank_order ASC
LIMIT :limit
"""

TOP_ASSOCIATION_RULES_SQL = """
SELECT
    level,
    antecedents,
    consequents,
    support,
    confidence,
    lift
FROM ml_association_rules
WHERE level = :level
ORDER BY lift DESC
LIMIT :limit
"""

SELLER_PERFORMANCE_TEMPLATE = """
SELECT
    s.seller_id,
    s.seller_state,
    COUNT(DISTINCT foi.order_id) AS orders,
    COUNT(*) AS items_sold,
    ROUND(SUM(foi.allocated_payment_value), 2) AS revenue,
    ROUND(SUM(foi.freight_value), 2) AS freight
FROM wh_fact_order_items foi
JOIN wh_dim_sellers s ON foi.seller_id = s.seller_id
WHERE {where_clause}
GROUP BY s.seller_id, s.seller_state
ORDER BY revenue DESC
LIMIT :limit
"""

PAYMENT_METHODS_SQL = """
SELECT
    p.payment_type,
    COUNT(DISTINCT p.order_id) AS orders,
    ROUND(SUM(p.payment_value), 2) AS total_value,
    ROUND(AVG(p.payment_installments), 2) AS avg_installments
FROM payments p
JOIN wh_fact_orders fo ON p.order_id = fo.order_id
WHERE fo.is_valid_order = 1
GROUP BY p.payment_type
ORDER BY total_value DESC
"""

DELIVERY_SLA_TEMPLATE = """
SELECT
    c.customer_state,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(fo.delivery_days), 2) AS avg_delivery_days,
    ROUND((SUM(fo.is_late_delivery) / NULLIF(COUNT(*), 0)) * 100, 2) AS late_delivery_pct
FROM wh_fact_orders fo
JOIN wh_dim_customers c ON fo.customer_id = c.customer_id
WHERE {where_clause} AND fo.delivery_days IS NOT NULL
GROUP BY c.customer_state
ORDER BY late_delivery_pct DESC
LIMIT :limit
"""
