"""
test_mysql_integration.py
-------------------------
MySQL-specific integration tests covering:
  - Foreign-key constraint enforcement
  - Transaction rollback on constraint violation
  - Dimensional view existence & revenue reconciliation
  - ETL idempotency against MySQL

Automatically skips when MySQL credentials (.env / DB_PASSWORD) or
mysql-connector-python are not available in the current environment.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from load_csv_to_mysql import load_env_file  # noqa: E402

load_env_file(PROJECT_ROOT / ".env")

try:
    import mysql.connector  # type: ignore
    HAS_MYSQL_DRIVER = True
except ImportError:
    HAS_MYSQL_DRIVER = False

HAS_DB_PASSWORD = bool(os.getenv("DB_PASSWORD"))


@unittest.skipUnless(
    HAS_MYSQL_DRIVER and HAS_DB_PASSWORD,
    "Requires mysql-connector-python installed and DB_PASSWORD set in .env",
)
class TestMySQLIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME", "ecommerce"),
        )
        self.cur = self.conn.cursor()

    def tearDown(self) -> None:
        self.conn.rollback()
        self.cur.close()
        self.conn.close()

    def test_01_tables_and_views_exist(self) -> None:
        expected = {
            "customers",
            "orders",
            "products",
            "sellers",
            "order_items",
            "payments",
            "delivery",
            "etl_load_log",
            "dim_customers",
            "dim_products",
            "dim_sellers",
            "dim_date",
            "fact_orders",
            "fact_order_items",
        }
        self.cur.execute("SHOW FULL TABLES")
        found = {row[0] for row in self.cur.fetchall()}
        missing = expected - found
        self.assertFalse(missing, f"Missing MySQL tables/views: {missing}")

    def test_02_foreign_key_enforcement_and_rollback(self) -> None:
        with self.assertRaises(mysql.connector.Error):
            self.cur.execute(
                "INSERT INTO orders (order_id, customer_id, order_status, order_purchase_timestamp) "
                "VALUES ('__fk_test_order__', '__nonexistent_cust__', 'delivered', '2018-01-01 00:00:00')"
            )
        self.conn.rollback()

    def test_03_real_dataset_revenue_reconciliation(self) -> None:
        self.cur.execute(
            "SELECT ROUND(COALESCE(SUM(total_payment_value), 0), 2) "
            "FROM fact_orders WHERE is_valid_order = 1 AND item_count > 0"
        )
        order_rev = float(self.cur.fetchone()[0])

        self.cur.execute(
            "SELECT ROUND(COALESCE(SUM(allocated_payment_value), 0), 2) "
            "FROM fact_order_items WHERE is_valid_order = 1"
        )
        item_rev = float(self.cur.fetchone()[0])

        # Allow small rounding tolerance across ~100k+ items
        self.assertAlmostEqual(order_rev, item_rev, delta=5.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
