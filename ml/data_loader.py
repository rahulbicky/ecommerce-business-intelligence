"""
ml/data_loader.py
-----------------
Validated MySQL data extraction helpers for all ML modules.
Reuses the dimensional warehouse views (`fact_orders`, `fact_order_items`,
`dim_products`, `vw_bi_rfm_customers`) to guarantee consistent business logic.
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def _fetch_df(conn: Any, query: str) -> pd.DataFrame:
    cur = conn.cursor()
    try:
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        return pd.DataFrame(rows, columns=cols)
    finally:
        cur.close()


def load_customer_rfm_data(conn: Any) -> pd.DataFrame:
    """Extract customer-level RFM features (valid orders) + SQL RFM comparison."""
    query = """
    WITH ref AS (
        SELECT MAX(order_purchase_timestamp) AS max_ts
        FROM fact_orders
        WHERE is_valid_order = 1
    )
    SELECT fo.customer_unique_id,
           DATEDIFF(r.max_ts, MAX(fo.order_purchase_timestamp)) AS recency_days,
           COUNT(DISTINCT fo.order_id)                          AS frequency,
           CAST(ROUND(SUM(fo.total_payment_value), 2) AS DOUBLE) AS monetary,
           COALESCE(rfm.rfm_segment, 'UNKNOWN')                 AS sql_rfm_segment
    FROM fact_orders fo
    CROSS JOIN ref r
    LEFT JOIN vw_bi_rfm_customers rfm
        ON fo.customer_unique_id = rfm.customer_unique_id
    WHERE fo.is_valid_order = 1
    GROUP BY fo.customer_unique_id, r.max_ts, rfm.rfm_segment
    """
    df = _fetch_df(conn, query)
    df["recency_days"] = pd.to_numeric(df["recency_days"], errors="coerce").fillna(0).astype(int)
    df["frequency"] = pd.to_numeric(df["frequency"], errors="coerce").fillna(1).astype(int)
    df["monetary"] = pd.to_numeric(df["monetary"], errors="coerce").fillna(0.0).astype(float)
    return df


def load_daily_revenue_series(conn: Any) -> pd.DataFrame:
    """Extract continuous daily valid-order revenue series (fast indexed base-table query)."""
    query = """
    WITH order_pay AS (
        SELECT order_id, SUM(payment_value) AS total_payment_value
        FROM payments
        GROUP BY order_id
    )
    SELECT DATE(o.order_purchase_timestamp)                              AS ds,
           COUNT(o.order_id)                                             AS orders,
           CAST(ROUND(COALESCE(SUM(op.total_payment_value), 0), 2) AS DOUBLE) AS y
    FROM orders o
    LEFT JOIN order_pay op ON o.order_id = op.order_id
    WHERE LOWER(o.order_status) NOT IN ('canceled', 'unavailable')
    GROUP BY DATE(o.order_purchase_timestamp)
    ORDER BY ds
    """
    df = _fetch_df(conn, query)
    df["ds"] = pd.to_datetime(df["ds"])
    df["y"] = pd.to_numeric(df["y"], errors="coerce").fillna(0.0).astype(float)
    df["orders"] = pd.to_numeric(df["orders"], errors="coerce").fillna(0).astype(int)
    return df


def load_category_daily_revenue(conn: Any, top_n_categories: int = 5) -> pd.DataFrame:
    """Extract daily allocated revenue for the top N English product categories."""
    query = f"""
    SELECT DATE(o.order_purchase_timestamp) AS ds,
           COALESCE(NULLIF(UPPER(TRIM(ct.product_category_name_english)), ''),
                    NULLIF(UPPER(TRIM(p.product_category)), ''), 'UNKNOWN') AS product_category,
           CAST(ROUND(SUM(oi.price + oi.freight_value), 2) AS DOUBLE) AS y
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    JOIN products p ON oi.product_id = p.product_id
    LEFT JOIN category_translation ct ON p.product_category = ct.product_category
    WHERE LOWER(o.order_status) NOT IN ('canceled', 'unavailable')
    GROUP BY DATE(o.order_purchase_timestamp), product_category
    """
    df = _fetch_df(conn, query)
    df["ds"] = pd.to_datetime(df["ds"])
    df["y"] = pd.to_numeric(df["y"], errors="coerce").fillna(0.0).astype(float)
    top_cats = (
        df.groupby("product_category")["y"]
        .sum()
        .sort_values(ascending=False)
        .head(int(top_n_categories))
        .index.tolist()
    )
    return df[df["product_category"].isin(top_cats)].sort_values(["product_category", "ds"]).reset_index(drop=True)


def load_order_items_for_basket(conn: Any) -> pd.DataFrame:
    """Extract valid order-item pairs with English product categories."""
    query = """
    SELECT foi.order_id,
           foi.order_item_id,
           foi.product_id,
           p.product_category
    FROM fact_order_items foi
    JOIN dim_products p ON foi.product_id = p.product_id
    WHERE foi.is_valid_order = 1
    ORDER BY foi.order_id, foi.order_item_id
    """
    return _fetch_df(conn, query)
