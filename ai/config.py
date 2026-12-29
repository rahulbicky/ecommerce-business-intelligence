"""
ai/config.py
------------
Security whitelists, SQL limits, and configurable LLM/DB settings.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, FrozenSet

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAX_SQL_ROWS = 200
SQL_TIMEOUT_MS = 30000
MAX_SQL_RETRIES = 2
MAX_HISTORY_TURNS = 6

# Strictly approved analytics views & aggregated ML tables (excludes raw PII / admin tables)
APPROVED_TABLES: FrozenSet[str] = frozenset(
    {
        "dim_customers",
        "dim_date",
        "dim_products",
        "dim_sellers",
        "fact_orders",
        "fact_order_items",
        "payments",
        "vw_bi_rfm_customers",
        "vw_bi_cohort_retention",
        "ml_customer_segment_summary",
        "ml_revenue_forecasts",
        "ml_forecast_metrics",
        "ml_category_forecasts",
        "ml_frequent_itemsets",
        "ml_association_rules",
        "ml_product_recommendations",
    }
)

BLOCKED_SCHEMAS: FrozenSet[str] = frozenset(
    {"information_schema", "mysql", "performance_schema", "sys"}
)

BLOCKED_FUNCTIONS: FrozenSet[str] = frozenset(
    {
        "load_file",
        "sleep",
        "benchmark",
        "sys_exec",
        "sys_eval",
        "user",
        "current_user",
        "session_user",
        "version",
        "database",
        "schema",
    }
)

SCHEMA_CONTEXT = """
Approved MySQL tables/views in database `ecommerce`:
1. fact_orders(order_id, customer_id, customer_unique_id, order_date_key, order_status, is_valid_order, order_purchase_timestamp, delivery_days, is_late_delivery, item_count, items_subtotal, freight_total, gross_order_value, total_payment_value, max_installments, payment_count, primary_payment_type)
   - Valid order filter: WHERE is_valid_order = 1
   - Total Revenue: SUM(total_payment_value)
   - AOV: AVG(total_payment_value)
2. fact_order_items(order_id, order_item_id, product_id, seller_id, customer_id, customer_unique_id, order_date_key, is_valid_order, price, freight_value, item_gross_value, allocated_payment_value)
   - Category/Seller revenue MUST use SUM(allocated_payment_value) WHERE is_valid_order = 1 (prevents multi-item payment double-counting).
3. dim_products(product_id, product_category) -- English uppercase categories
4. dim_customers(customer_id, customer_unique_id, customer_city, customer_state)
5. dim_sellers(seller_id, seller_city, seller_state)
6. dim_date(date_key, year_num, quarter_num, month_num, month_name, year_month_str, day_of_week, is_weekend)
7. payments(order_id, payment_sequential, payment_type, payment_installments, payment_value)
8. vw_bi_rfm_customers(customer_unique_id, recency_days, frequency, monetary, r_score, f_score, m_score, rfm_segment)
9. vw_bi_cohort_retention(cohort_month, cohort_size, months_since_first, active_customers, retention_pct)
10. ml_customer_segment_summary(cluster_id, segment_label, customer_count, customer_share_pct, avg_recency_days, avg_frequency, avg_monetary, total_revenue, recommendation)
11. ml_revenue_forecasts(granularity, horizon_label, forecast_date, model_name, predicted_revenue, lower_ci, upper_ci)
12. ml_forecast_metrics(model_name, granularity, mae, rmse, mape, wape, smape, is_best, train_start, train_end, test_start, test_end)
13. ml_category_forecasts(product_category, forecast_date, model_name, predicted_revenue, lower_ci, upper_ci)
14. ml_frequent_itemsets(level, itemset_str, item_count, support)
15. ml_association_rules(level, antecedents, consequents, support, confidence, lift, leverage, conviction)
16. ml_product_recommendations(level, source_item, recommended_item, rank_order, score_type, support, confidence, lift)
""".strip()


def get_readonly_mysql_connection() -> Any:
    """Connect using the dedicated read-only MySQL account (fails closed if unconfigured)."""
    import mysql.connector

    load_dotenv(PROJECT_ROOT / ".env")
    user = os.getenv("DB_READONLY_USER")
    password = os.getenv("DB_READONLY_PASSWORD")
    if not user or not password:
        raise RuntimeError(
            "Read-only MySQL credentials (DB_READONLY_USER / DB_READONLY_PASSWORD) are not configured in .env. "
            "Run sql/readonly_user.sql in MySQL and set both variables in .env."
        )
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=user,
        password=password,
        database=os.getenv("DB_NAME", "ecommerce"),
        connection_timeout=5,
    )
