"""
scripts/refresh_warehouse.py
----------------------------
Atomically populates/refreshes the materialized MySQL warehouse tables
(wh_dim_*, wh_fact_*, wh_rfm_customers, wh_cohort_retention) using staging-table
swaps (RENAME TABLE) and records freshness metadata in wh_refresh_metadata.

Requires privileged MySQL credentials (DB_USER / DB_PASSWORD) from .env.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import mysql.connector
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DDL_PATH = PROJECT_ROOT / "sql" / "warehouse_materialized.sql"

WH_TABLES: List[Tuple[str, str, str]] = [
    ("wh_dim_customers", "SELECT * FROM dim_customers", ""),
    ("wh_dim_products", "SELECT * FROM dim_products", ""),
    ("wh_dim_sellers", "SELECT * FROM dim_sellers", ""),
    ("wh_dim_date", "SELECT * FROM dim_date", ""),
    (
        "wh_fact_orders",
        "SELECT * FROM fact_orders",
        "SELECT ROUND(SUM(total_payment_value), 2) FROM wh_fact_orders WHERE is_valid_order = 1",
    ),
    (
        "wh_fact_order_items",
        "SELECT * FROM fact_order_items",
        "SELECT ROUND(SUM(allocated_payment_value), 2) FROM wh_fact_order_items WHERE is_valid_order = 1",
    ),
    (
        "wh_rfm_customers",
        """
        WITH reference_date AS (
            SELECT MAX(order_purchase_timestamp) AS max_ts
            FROM wh_fact_orders
            WHERE is_valid_order = 1
        ),
        customer_rfm AS (
            SELECT fo.customer_unique_id,
                   DATEDIFF(r.max_ts, MAX(fo.order_purchase_timestamp)) AS recency_days,
                   COUNT(DISTINCT fo.order_id)                          AS frequency,
                   ROUND(SUM(fo.total_payment_value), 2)                AS monetary
            FROM wh_fact_orders fo
            CROSS JOIN reference_date r
            WHERE fo.is_valid_order = 1
            GROUP BY fo.customer_unique_id, r.max_ts
        ),
        rfm_scores AS (
            SELECT customer_unique_id,
                   recency_days,
                   frequency,
                   monetary,
                   NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
                   NTILE(5) OVER (ORDER BY frequency ASC)     AS f_score,
                   NTILE(5) OVER (ORDER BY monetary ASC)      AS m_score
            FROM customer_rfm
        )
        SELECT customer_unique_id,
               recency_days,
               frequency,
               monetary,
               r_score,
               f_score,
               m_score,
               CASE
                   WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
                   WHEN r_score >= 3 AND f_score >= 3                  THEN 'Loyal Customers'
                   WHEN r_score >= 4 AND f_score <= 2                  THEN 'Recent Customers'
                   WHEN r_score <= 2 AND f_score >= 3                  THEN 'At Risk'
                   ELSE 'Hibernating / Low Engagement'
               END AS rfm_segment
        FROM rfm_scores
        """,
        "SELECT ROUND(SUM(monetary), 2) FROM wh_rfm_customers",
    ),
    (
        "wh_cohort_retention",
        """
        WITH customer_cohorts AS (
            SELECT customer_unique_id,
                   DATE_FORMAT(MIN(order_purchase_timestamp), '%Y-%m-01') AS cohort_month
            FROM wh_fact_orders
            WHERE is_valid_order = 1
            GROUP BY customer_unique_id
        ),
        customer_activity AS (
            SELECT fo.customer_unique_id,
                   c.cohort_month,
                   TIMESTAMPDIFF(
                       MONTH,
                       c.cohort_month,
                       DATE_FORMAT(fo.order_purchase_timestamp, '%Y-%m-01')
                   ) AS months_since_first
            FROM wh_fact_orders fo
            JOIN customer_cohorts c ON fo.customer_unique_id = c.customer_unique_id
            WHERE fo.is_valid_order = 1
        ),
        cohort_sizes AS (
            SELECT cohort_month,
                   COUNT(DISTINCT customer_unique_id) AS cohort_size
            FROM customer_cohorts
            GROUP BY cohort_month
        )
        SELECT a.cohort_month,
               s.cohort_size,
               a.months_since_first,
               COUNT(DISTINCT a.customer_unique_id) AS active_customers,
               ROUND(
                   (COUNT(DISTINCT a.customer_unique_id) / NULLIF(s.cohort_size, 0)) * 100,
                   2
               ) AS retention_pct
        FROM customer_activity a
        JOIN cohort_sizes s ON a.cohort_month = s.cohort_month
        GROUP BY a.cohort_month, s.cohort_size, a.months_since_first
        """,
        "",
    ),
    (
        "wh_agg_executive_summary",
        """
        WITH k AS (
            SELECT
                COUNT(*) AS total_orders,
                COUNT(DISTINCT customer_unique_id) AS unique_customers,
                ROUND(COALESCE(SUM(total_payment_value), 0), 2) AS total_revenue,
                ROUND(COALESCE(AVG(total_payment_value), 0), 2) AS aov,
                ROUND(
                    (1 - (
                        SUM(CASE WHEN delivery_days IS NOT NULL THEN is_late_delivery ELSE 0 END)
                        / NULLIF(SUM(CASE WHEN delivery_days IS NOT NULL THEN 1 ELSE 0 END), 0)
                    )) * 100,
                    2
                ) AS on_time_delivery_pct,
                ROUND(COALESCE(AVG(CASE WHEN delivery_days IS NOT NULL THEN delivery_days END), 0), 2) AS avg_delivery_days
            FROM wh_fact_orders
            WHERE is_valid_order = 1
        ),
        c AS (
            SELECT customer_unique_id, COUNT(DISTINCT order_id) AS n
            FROM wh_fact_orders
            WHERE is_valid_order = 1
            GROUP BY customer_unique_id
        ),
        r AS (
            SELECT
                COALESCE(SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END), 0) AS repeat_customers,
                ROUND(COALESCE((SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)) * 100, 0), 2) AS repeat_purchase_rate
            FROM c
        )
        SELECT 1 AS summary_id, k.total_orders, k.unique_customers, k.total_revenue, k.aov,
               r.repeat_customers, r.repeat_purchase_rate, k.on_time_delivery_pct, k.avg_delivery_days
        FROM k CROSS JOIN r
        """,
        "SELECT total_revenue FROM wh_agg_executive_summary WHERE summary_id = 1",
    ),
    (
        "wh_agg_category_summary",
        """
        SELECT
            p.product_category,
            ROUND(SUM(foi.allocated_payment_value), 2) AS revenue,
            COUNT(DISTINCT foi.order_id) AS orders,
            COUNT(*) AS items_sold
        FROM wh_fact_order_items foi
        JOIN wh_dim_products p ON foi.product_id = p.product_id
        WHERE foi.is_valid_order = 1
        GROUP BY p.product_category
        """,
        "SELECT ROUND(SUM(revenue), 2) FROM wh_agg_category_summary",
    ),
    (
        "wh_agg_seller_summary",
        """
        SELECT
            s.seller_id,
            s.seller_state,
            COUNT(DISTINCT foi.order_id) AS orders,
            COUNT(*) AS items_sold,
            ROUND(SUM(foi.allocated_payment_value), 2) AS revenue,
            ROUND(SUM(foi.freight_value), 2) AS freight
        FROM wh_fact_order_items foi
        JOIN wh_dim_sellers s ON foi.seller_id = s.seller_id
        WHERE foi.is_valid_order = 1
        GROUP BY s.seller_id, s.seller_state
        """,
        "SELECT ROUND(SUM(revenue), 2) FROM wh_agg_seller_summary",
    ),
]


def _get_admin_connection():
    load_dotenv(PROJECT_ROOT / ".env")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    if not user or not password:
        raise RuntimeError("Admin DB_USER / DB_PASSWORD must be configured in .env")
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=user,
        password=password,
        database=os.getenv("DB_NAME", "ecommerce"),
        autocommit=False,
    )


def _apply_ddl(cur) -> None:
    sql_text = DDL_PATH.read_text(encoding="utf-8")
    cleaned_lines = [
        ln for ln in sql_text.splitlines()
        if ln.strip() and not ln.strip().startswith("--")
    ]
    cleaned_sql = "\n".join(cleaned_lines)
    for stmt in cleaned_sql.split(";"):
        s = stmt.strip()
        if s:
            cur.execute(s)


def _grant_readonly(cur) -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    ro_user = os.getenv("DB_READONLY_USER", "ecommerce_readonly")
    db_name = os.getenv("DB_NAME", "ecommerce")
    tables = [t[0] for t in WH_TABLES] + ["wh_refresh_metadata"]
    try:
        for tbl in tables:
            cur.execute(f"GRANT SELECT ON {db_name}.{tbl} TO '{ro_user}'@'localhost'")
        cur.execute(
            f"GRANT SELECT (cluster_id, segment_label, recency_days, frequency, monetary, pca_1, pca_2, model_version) "
            f"ON {db_name}.ml_customer_segments TO '{ro_user}'@'localhost'"
        )
        cur.execute("FLUSH PRIVILEGES")
    except Exception:
        # Non-fatal if readonly user has not been created yet
        pass


def refresh_warehouse() -> List[Dict[str, object]]:
    """Atomically refresh all materialized warehouse tables and return metadata."""
    conn = _get_admin_connection()
    cur = conn.cursor()
    results: List[Dict[str, object]] = []
    try:
        _apply_ddl(cur)
        conn.commit()

        for table_name, select_sql, checksum_sql in WH_TABLES:
            t0 = time.perf_counter()
            staging = f"{table_name}_new"
            backup = f"{table_name}_old"

            cur.execute(f"DROP TABLE IF EXISTS {staging}")
            cur.execute(f"DROP TABLE IF EXISTS {backup}")
            cur.execute(f"CREATE TABLE {staging} LIKE {table_name}")
            cur.execute(f"INSERT INTO {staging} {select_sql}")
            conn.commit()

            # Atomic table swap
            cur.execute(f"RENAME TABLE {table_name} TO {backup}, {staging} TO {table_name}")
            cur.execute(f"DROP TABLE IF EXISTS {backup}")

            cur.execute(f"SELECT COUNT(*) FROM {table_name}")
            row_count = int(cur.fetchone()[0])

            checksum_val = None
            if checksum_sql:
                cur.execute(checksum_sql)
                raw = cur.fetchone()[0]
                checksum_val = float(raw) if raw is not None else None

            duration_ms = int((time.perf_counter() - t0) * 1000)
            now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
            cur.execute(
                """
                INSERT INTO wh_refresh_metadata
                    (table_name, row_count, checksum_revenue, duration_ms, status, refreshed_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    row_count = VALUES(row_count),
                    checksum_revenue = VALUES(checksum_revenue),
                    duration_ms = VALUES(duration_ms),
                    status = VALUES(status),
                    refreshed_at = VALUES(refreshed_at)
                """,
                (table_name, row_count, checksum_val, duration_ms, "SUCCESS", now_dt),
            )
            conn.commit()
            results.append(
                {
                    "table_name": table_name,
                    "row_count": row_count,
                    "checksum_revenue": checksum_val,
                    "duration_ms": duration_ms,
                    "status": "SUCCESS",
                }
            )

        _grant_readonly(cur)
        conn.commit()
    finally:
        cur.close()
        conn.close()
    return results


if __name__ == "__main__":
    summary = refresh_warehouse()
    for item in summary:
        print(
            f"{item['table_name']:22s} | rows={item['row_count']:7d} | "
            f"rev={item['checksum_revenue']} | {item['duration_ms']} ms"
        )
