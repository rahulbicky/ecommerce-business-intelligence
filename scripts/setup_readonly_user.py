"""
setup_readonly_user.py
----------------------
Provisions the least-privilege MySQL read-only user (`ecommerce_readonly`)
and stores its credentials in `.env` (never printed or committed).
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    env_path = ROOT / ".env"
    load_dotenv(env_path)

    ro_user = os.getenv("DB_READONLY_USER") or "ecommerce_readonly"
    ro_pass = os.getenv("DB_READONLY_PASSWORD")
    if not ro_pass or ro_pass == "your_readonly_password_here":
        ro_pass = secrets.token_urlsafe(18)
        lines = env_path.read_text(encoding="utf-8").splitlines()
        new_lines = [l for l in lines if not l.startswith(("DB_READONLY_USER=", "DB_READONLY_PASSWORD="))]
        new_lines.extend([f"DB_READONLY_USER={ro_user}", f"DB_READONLY_PASSWORD={ro_pass}"])
        env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    conn = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "ecommerce"),
    )
    cur = conn.cursor()
    try:
        cur.execute(f"CREATE USER IF NOT EXISTS '{ro_user}'@'localhost' IDENTIFIED BY %s", (ro_pass,))
        cur.execute(f"ALTER USER '{ro_user}'@'localhost' IDENTIFIED BY %s", (ro_pass,))
        cur.execute(f"REVOKE ALL PRIVILEGES, GRANT OPTION FROM '{ro_user}'@'localhost'")
        approved = (
            "dim_customers", "dim_date", "dim_products", "dim_sellers",
            "fact_orders", "fact_order_items", "payments",
            "vw_bi_rfm_customers", "vw_bi_cohort_retention",
            "ml_customer_segment_summary", "ml_revenue_forecasts",
            "ml_forecast_metrics", "ml_category_forecasts",
            "ml_frequent_itemsets", "ml_association_rules", "ml_product_recommendations",
        )
        for tbl in approved:
            cur.execute(f"GRANT SELECT ON ecommerce.{tbl} TO '{ro_user}'@'localhost'")
        cur.execute("FLUSH PRIVILEGES")
        conn.commit()
        print(f"Provisioned read-only MySQL user '{ro_user}' with SELECT on {len(approved)} approved objects.")
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
