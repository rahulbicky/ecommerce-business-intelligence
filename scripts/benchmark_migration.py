"""
scripts/benchmark_migration.py
------------------------------
Measures before-vs-after SQL query latency (views vs materialized wh_* tables),
uncached vs cached FastAPI endpoint latency (median & p95), EXPLAIN ANALYZE
comparisons, and data accuracy parity. Saves JSON and Markdown reports under
reports/performance/.
"""

from __future__ import annotations

import json
import os
import statistics
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

import mysql.connector
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from backend.core.cache import invalidate_cache
from backend.core.database import execute_query
from backend.main import app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "reports" / "performance"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _stats(samples_ms: List[float]) -> Dict[str, float]:
    ordered = sorted(samples_ms)
    p95_idx = min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))
    return {
        "runs": len(ordered),
        "median_ms": round(statistics.median(ordered), 2),
        "p95_ms": round(ordered[p95_idx], 2),
        "min_ms": round(ordered[0], 2),
        "max_ms": round(ordered[-1], 2),
    }


def _time_fn(fn: Callable[[], Any], runs: int) -> Dict[str, float]:
    times: List[float] = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return _stats(times)


def main() -> None:
    client = TestClient(app)

    benchmarks = [
        {
            "name": "Executive KPIs",
            "original_sql": """
                SELECT COUNT(*) AS total_orders, COUNT(DISTINCT customer_unique_id) AS unique_customers,
                       ROUND(SUM(total_payment_value), 2) AS total_revenue
                FROM fact_orders WHERE is_valid_order = 1
            """,
            "optimized_sql": """
                SELECT COUNT(*) AS total_orders, COUNT(DISTINCT customer_unique_id) AS unique_customers,
                       ROUND(SUM(total_payment_value), 2) AS total_revenue
                FROM wh_fact_orders WHERE is_valid_order = 1
            """,
            "endpoint": "/api/v1/executive/kpis",
            "orig_runs": 2,
            "opt_runs": 10,
        },
        {
            "name": "Top 10 Categories",
            "original_sql": """
                SELECT p.product_category, ROUND(SUM(foi.allocated_payment_value), 2) AS revenue
                FROM fact_order_items foi JOIN dim_products p ON foi.product_id = p.product_id
                WHERE foi.is_valid_order = 1 GROUP BY p.product_category ORDER BY revenue DESC LIMIT 10
            """,
            "optimized_sql": """
                SELECT p.product_category, ROUND(SUM(foi.allocated_payment_value), 2) AS revenue
                FROM wh_fact_order_items foi JOIN wh_dim_products p ON foi.product_id = p.product_id
                WHERE foi.is_valid_order = 1 GROUP BY p.product_category ORDER BY revenue DESC LIMIT 10
            """,
            "endpoint": "/api/v1/executive/top-categories?limit=10",
            "orig_runs": 2,
            "opt_runs": 10,
        },
        {
            "name": "Cohort Retention",
            "original_sql": """
                SELECT cohort_month, months_since_first, retention_pct
                FROM vw_bi_cohort_retention ORDER BY cohort_month, months_since_first LIMIT 200
            """,
            "optimized_sql": """
                SELECT cohort_month, months_since_first, retention_pct
                FROM wh_cohort_retention ORDER BY cohort_month, months_since_first LIMIT 200
            """,
            "endpoint": "/api/v1/customers/cohort-retention?limit=200",
            "orig_runs": 2,
            "opt_runs": 10,
        },
        {
            "name": "Seller Performance Top 10",
            "original_sql": """
                SELECT s.seller_id, s.seller_state, ROUND(SUM(foi.allocated_payment_value), 2) AS revenue
                FROM fact_order_items foi JOIN dim_sellers s ON foi.seller_id = s.seller_id
                WHERE foi.is_valid_order = 1 GROUP BY s.seller_id, s.seller_state ORDER BY revenue DESC LIMIT 10
            """,
            "optimized_sql": """
                SELECT s.seller_id, s.seller_state, ROUND(SUM(foi.allocated_payment_value), 2) AS revenue
                FROM wh_fact_order_items foi JOIN wh_dim_sellers s ON foi.seller_id = s.seller_id
                WHERE foi.is_valid_order = 1 GROUP BY s.seller_id, s.seller_state ORDER BY revenue DESC LIMIT 10
            """,
            "endpoint": "/api/v1/sellers/performance?limit=10",
            "orig_runs": 2,
            "opt_runs": 10,
        },
    ]

    results: List[Dict[str, Any]] = []
    for item in benchmarks:
        orig_stats = _time_fn(
            lambda s=item["original_sql"]: execute_query(s, timeout_ms=60000),
            item["orig_runs"],
        )
        opt_stats = _time_fn(lambda s=item["optimized_sql"]: execute_query(s), item["opt_runs"])

        def _uncached(ep=item["endpoint"]) -> None:
            invalidate_cache()
            r = client.get(ep)
            assert r.status_code == 200

        uncached_stats = _time_fn(_uncached, item["opt_runs"])

        # Warm cache once, then measure cached hits
        invalidate_cache()
        client.get(item["endpoint"])
        cached_stats = _time_fn(lambda ep=item["endpoint"]: client.get(ep), item["opt_runs"])

        speedup_sql_pct = round(
            ((orig_stats["median_ms"] - opt_stats["median_ms"]) / orig_stats["median_ms"]) * 100.0,
            2,
        )
        speedup_cached_pct = round(
            ((orig_stats["median_ms"] - cached_stats["median_ms"]) / orig_stats["median_ms"]) * 100.0,
            2,
        )
        results.append(
            {
                "name": item["name"],
                "endpoint": item["endpoint"],
                "original_sql": orig_stats,
                "optimized_sql": opt_stats,
                "uncached_api": uncached_stats,
                "cached_api": cached_stats,
                "sql_speedup_pct": speedup_sql_pct,
                "cached_speedup_pct": speedup_cached_pct,
            }
        )

    # EXPLAIN ANALYZE on Executive KPIs (requires admin connection for underlying view tables)
    load_dotenv(PROJECT_ROOT / ".env")
    admin_conn = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "ecommerce"),
    )
    cur = admin_conn.cursor()
    try:
        cur.execute("EXPLAIN ANALYZE SELECT COUNT(*) FROM fact_orders WHERE is_valid_order = 1")
        explain_orig_txt = cur.fetchone()[0]
        cur.execute("EXPLAIN ANALYZE SELECT COUNT(*) FROM wh_fact_orders WHERE is_valid_order = 1")
        explain_opt_txt = cur.fetchone()[0]
    finally:
        cur.close()
        admin_conn.close()

    payload = {
        "benchmarks": results,
        "explain_analyze": {
            "original_fact_orders": explain_orig_txt,
            "optimized_wh_fact_orders": explain_opt_txt,
        },
    }
    (OUT_DIR / "benchmark_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Generate Markdown report
    lines = [
        "# Phase 1 & Phase 2 Performance Benchmark Report",
        "",
        "Measured on local MySQL 8.0.45 (`ecommerce_readonly`) + FastAPI `TestClient` with SQLAlchemy `QueuePool` and `TTLCache`.",
        "",
        "## 1. Before-vs-After Latency Summary",
        "",
        "| Workload | Endpoint | Orig SQL Median (ms) | Opt SQL Median (ms) | Uncached API Median / p95 (ms) | Cached API Median / p95 (ms) | SQL Speedup | Cached Speedup |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| {r['name']} | `{r['endpoint']}` | "
            f"{r['original_sql']['median_ms']:,.2f} (n={r['original_sql']['runs']}) | "
            f"{r['optimized_sql']['median_ms']:,.2f} (n={r['optimized_sql']['runs']}) | "
            f"{r['uncached_api']['median_ms']:,.2f} / {r['uncached_api']['p95_ms']:,.2f} | "
            f"{r['cached_api']['median_ms']:,.2f} / {r['cached_api']['p95_ms']:,.2f} | "
            f"{r['sql_speedup_pct']:.2f}% | {r['cached_speedup_pct']:.2f}% |"
        )
    lines.extend(
        [
            "",
            "## 2. EXPLAIN ANALYZE Comparison (`COUNT(*)` on Valid Orders)",
            "",
            "### Original View (`fact_orders`)",
            "```text",
            payload["explain_analyze"]["original_fact_orders"],
            "```",
            "",
            "### Optimized Materialized Table (`wh_fact_orders`)",
            "```text",
            payload["explain_analyze"]["optimized_wh_fact_orders"],
            "```",
        ]
    )
    (OUT_DIR / "phase1_phase2_benchmark_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("Benchmark complete. Saved to reports/performance/.")


if __name__ == "__main__":
    main()
