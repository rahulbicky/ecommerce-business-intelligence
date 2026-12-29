"""
ml/train_all.py
---------------
Single-command orchestrator for the complete ML pipeline:
    python -m ml.train_all
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from ml.config import SQL_DIR, ensure_directories, get_mysql_connection
from ml.customer_segmentation import run_customer_segmentation
from ml.market_basket import run_market_basket
from ml.revenue_forecasting import run_revenue_forecasting

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("ml_train_all")


def apply_ml_schema(conn) -> None:
    cur = conn.cursor()
    try:
        text = "\n".join(
            l for l in (SQL_DIR / "ml_schema.sql").read_text(encoding="utf-8").splitlines()
            if not l.lstrip().startswith("--")
        )
        for stmt in [s.strip() for s in text.split(";") if s.strip()]:
            cur.execute(stmt)
        conn.commit()
    finally:
        cur.close()


def main() -> None:
    t0 = time.time()
    ensure_directories()
    conn = get_mysql_connection()
    try:
        logger.info("Applying sql/ml_schema.sql...")
        apply_ml_schema(conn)

        logger.info("1/3 Running ML Customer Segmentation (K-Means)...")
        seg_res = run_customer_segmentation(conn=conn, persist=True)
        logger.info(
            "Segmentation done: N=%d, K=%d, Silhouette=%.4f, DBI=%.4f",
            seg_res["customers_processed"],
            seg_res["selected_k"],
            seg_res["silhouette_score"],
            seg_res["davies_bouldin_index"],
        )

        logger.info("2/3 Running Revenue & Sales Forecasting...")
        fc_res = run_revenue_forecasting(conn=conn, persist=True)
        logger.info(
            "Forecasting done: best=%s, 30d_total=%.2f, 90d_total=%.2f",
            fc_res["best_model"],
            fc_res["forecast_30d_total"],
            fc_res["forecast_90d_total"],
        )

        logger.info("3/3 Running Market Basket Analysis (FP-Growth)...")
        mb_res = run_market_basket(conn=conn, persist=True)
        logger.info(
            "Market Basket done: tx=%d, cat_rules=%d, prod_rules=%d",
            mb_res["transactions_analyzed"],
            mb_res["category_association_rules"],
            mb_res["product_association_rules"],
        )
    finally:
        conn.close()

    logger.info("All ML pipelines completed in %.2fs.", time.time() - t0)


if __name__ == "__main__":
    main()
