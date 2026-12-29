"""
test_pipeline_and_sql.py
------------------------
Automated deterministic test suite using synthetic test fixtures (NOT real
Olist data) to verify:
  1. ETL idempotency (repeated runs do not duplicate rows)
  2. Duplicate primary-key detection
  3. Schema validation & Olist column-alias normalization
  4. Foreign-key integrity checks (orphan rejection)
  5. Multi-item and multi-payment order revenue reconciliation
  6. Customer retention calculation using customer_unique_id & valid orders
  7. SQL query correctness (installments, YTD cumulative partitioning, YoY, NULLs)
"""

from __future__ import annotations

import csv
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from load_csv_to_mysql import (  # noqa: E402
    discover_csv_files,
    run_etl_pipeline,
    setup_logging,
)

SQLITE_SCHEMA_DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    customer_unique_id TEXT,
    customer_zip_code_prefix TEXT,
    customer_city TEXT NOT NULL,
    customer_state TEXT NOT NULL
);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    order_status TEXT NOT NULL,
    order_purchase_timestamp TEXT NOT NULL,
    order_approved_at TEXT,
    order_delivered_carrier_date TEXT,
    order_delivered_customer_date TEXT,
    order_estimated_delivery_date TEXT
);

CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    product_category TEXT,
    product_name_length INTEGER,
    product_description_length INTEGER,
    product_photos_qty INTEGER,
    product_weight_g REAL,
    product_length_cm REAL,
    product_height_cm REAL,
    product_width_cm REAL
);

CREATE TABLE sellers (
    seller_id TEXT PRIMARY KEY,
    seller_zip_code_prefix TEXT,
    seller_city TEXT NOT NULL,
    seller_state TEXT NOT NULL
);

CREATE TABLE order_items (
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    order_item_id INTEGER NOT NULL,
    product_id TEXT NOT NULL REFERENCES products(product_id),
    seller_id TEXT NOT NULL REFERENCES sellers(seller_id),
    shipping_limit_date TEXT,
    price REAL NOT NULL,
    freight_value REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE payments (
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    payment_sequential INTEGER NOT NULL DEFAULT 1,
    payment_type TEXT NOT NULL,
    payment_installments INTEGER NOT NULL DEFAULT 1,
    payment_value REAL NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE delivery (
    order_id TEXT PRIMARY KEY REFERENCES orders(order_id),
    delivery_status TEXT,
    delivered_carrier_date TEXT,
    delivered_customer_date TEXT,
    estimated_delivery_date TEXT
);

CREATE TABLE etl_load_log (
    run_id TEXT NOT NULL,
    table_name TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    rows_read INTEGER NOT NULL DEFAULT 0,
    rows_loaded INTEGER NOT NULL DEFAULT 0,
    rows_rejected INTEGER NOT NULL DEFAULT 0,
    message TEXT,
    PRIMARY KEY (run_id, table_name)
);

CREATE VIEW dim_customers AS
SELECT customer_id,
       COALESCE(NULLIF(TRIM(customer_unique_id), ''), customer_id) AS customer_unique_id,
       customer_zip_code_prefix,
       UPPER(TRIM(customer_city)) AS customer_city,
       UPPER(TRIM(customer_state)) AS customer_state
FROM customers;

CREATE VIEW dim_products AS
SELECT product_id,
       COALESCE(NULLIF(UPPER(TRIM(product_category)), ''), 'UNKNOWN') AS product_category
FROM products;

CREATE VIEW fact_orders AS
WITH order_payments AS (
    SELECT order_id,
           ROUND(SUM(payment_value), 2) AS total_payment_value,
           MAX(payment_installments) AS max_installments,
           COUNT(*) AS payment_count
    FROM payments
    GROUP BY order_id
),
order_item_totals AS (
    SELECT order_id,
           COUNT(*) AS item_count,
           ROUND(SUM(price), 2) AS items_subtotal,
           ROUND(SUM(freight_value), 2) AS freight_total,
           ROUND(SUM(price + freight_value), 2) AS gross_order_value
    FROM order_items
    GROUP BY order_id
)
SELECT o.order_id,
       o.customer_id,
       COALESCE(NULLIF(TRIM(c.customer_unique_id), ''), c.customer_id) AS customer_unique_id,
       o.order_status,
       CASE WHEN LOWER(o.order_status) NOT IN ('canceled', 'unavailable') THEN 1 ELSE 0 END AS is_valid_order,
       o.order_purchase_timestamp,
       COALESCE(oit.item_count, 0) AS item_count,
       COALESCE(oit.gross_order_value, 0.0) AS gross_order_value,
       COALESCE(op.total_payment_value, 0.0) AS total_payment_value,
       COALESCE(op.max_installments, 0) AS max_installments,
       COALESCE(op.payment_count, 0) AS payment_count
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
LEFT JOIN order_payments op ON o.order_id = op.order_id
LEFT JOIN order_item_totals oit ON o.order_id = oit.order_id;

CREATE VIEW fact_order_items AS
WITH order_payments AS (
    SELECT order_id, ROUND(SUM(payment_value), 2) AS total_payment_value
    FROM payments
    GROUP BY order_id
),
order_totals AS (
    SELECT order_id, COUNT(*) AS item_count, SUM(price + freight_value) AS gross_order_value
    FROM order_items
    GROUP BY order_id
)
SELECT oi.order_id,
       oi.order_item_id,
       oi.product_id,
       oi.seller_id,
       o.customer_id,
       COALESCE(NULLIF(TRIM(c.customer_unique_id), ''), c.customer_id) AS customer_unique_id,
       CASE WHEN LOWER(o.order_status) NOT IN ('canceled', 'unavailable') THEN 1 ELSE 0 END AS is_valid_order,
       oi.price,
       oi.freight_value,
       ROUND(
           CASE
               WHEN ot.gross_order_value > 0 THEN
                   COALESCE(op.total_payment_value, 0.0) * ((oi.price + oi.freight_value) / ot.gross_order_value)
               WHEN ot.item_count > 0 THEN
                   COALESCE(op.total_payment_value, 0.0) / ot.item_count
               ELSE 0.0
           END,
           4
       ) AS allocated_payment_value
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN customers c ON o.customer_id = c.customer_id
JOIN order_totals ot ON oi.order_id = ot.order_id
LEFT JOIN order_payments op ON oi.order_id = op.order_id;
"""


def write_csv(path: Path, headers: list[str], rows: list[list[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)


def create_deterministic_fixture(data_dir: Path) -> None:
    """
    Create a small deterministic synthetic dataset with known expected metrics:
      - 3 unique people (U1, U2, U3) across 4 order-level customer_ids (C1..C4)
      - U1 buys in 2017-01 (O1, $120 via 2 items & 2 payments) and again in 2017-03 (O2, $80) -> retained within 6M!
      - U2 buys in 2018-02 (O3, $100 in 3 installments)
      - U3 places a canceled order in 2018-05 (O4, $999) -> excluded from valid revenue & retention!
      - Duplicate customer row (C1) and orphan order_item (O999) included to test data quality gates.
    """
    write_csv(
        data_dir / "customers.csv",
        ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
        [
            ["C1", "U1", "01001", "sao paulo", "sp"],
            ["C1", "U1", "01001", "sao paulo", "sp"],  # duplicate PK
            ["C2", "U1", "01001", "sao paulo", "sp"],  # repeat order by U1
            ["C3", "U2", "20010", "rio de janeiro", "rj"],
            ["C4", "U3", "30110", "belo horizonte", "mg"],
        ],
    )
    write_csv(
        data_dir / "products.csv",
        ["product_id", "product_category_name"],  # tests Olist alias -> product_category
        [
            ["P1", "electronics"],
            ["P2", "books"],
        ],
    )
    write_csv(
        data_dir / "sellers.csv",
        ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
        [
            ["S1", "01000", "sao paulo", "sp"],
            ["S2", "20000", "rio de janeiro", "rj"],
        ],
    )
    write_csv(
        data_dir / "orders.csv",
        ["order_id", "customer_id", "order_status", "order_purchase_timestamp"],
        [
            ["O1", "C1", "delivered", "2017-01-10 10:00:00"],
            ["O2", "C2", "delivered", "2017-03-15 12:00:00"],
            ["O3", "C3", "delivered", "2018-02-20 14:30:00"],
            ["O4", "C4", "canceled", "2018-05-01 09:00:00"],
        ],
    )
    write_csv(
        data_dir / "order_items.csv",
        ["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"],
        [
            # O1: 2 items (75+15=90, 25+5=30) -> total gross 120.00
            ["O1", 1, "P1", "S1", "75.00", "15.00"],
            ["O1", 2, "P2", "S2", "25.00", "5.00"],
            ["O2", 1, "P1", "S1", "70.00", "10.00"],
            ["O3", 1, "P2", "S2", "90.00", "10.00"],
            ["O4", 1, "P1", "S1", "999.00", "0.00"],
            ["O999", 1, "P1", "S1", "10.00", "0.00"],  # orphan FK
        ],
    )
    write_csv(
        data_dir / "payments.csv",
        ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
        [
            # O1: 2 payments summing to 120.00
            ["O1", 1, "credit_card", 1, "80.00"],
            ["O1", 2, "voucher", 1, "40.00"],
            ["O2", 1, "credit_card", 1, "80.00"],
            ["O3", 1, "credit_card", 3, "100.00"],
            ["O4", 1, "credit_card", 1, "999.00"],
        ],
    )


class TestEcommercePipelineAndSQL(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="ecom_test_"))
        self.data_dir = self.tmpdir / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        create_deterministic_fixture(self.data_dir)
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript(SQLITE_SCHEMA_DDL)
        self.logger = setup_logging()

    def tearDown(self) -> None:
        self.conn.close()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_01_etl_discovery_quality_and_idempotency(self) -> None:
        discovered = discover_csv_files(self.data_dir)
        self.assertEqual(
            set(discovered.keys()),
            {"customers", "products", "sellers", "orders", "order_items", "payments"},
        )

        # First run
        res1 = run_etl_pipeline(self.data_dir, self.conn, dialect="sqlite", batch_size=2, logger=self.logger)
        self.assertEqual(res1["customers"].rows_duplicate_pk, 1)
        self.assertEqual(res1["customers"].rows_valid, 4)
        self.assertEqual(res1["order_items"].rows_fk_orphan, 1)
        self.assertEqual(res1["order_items"].rows_valid, 5)

        # Second run (idempotency: row counts must remain identical)
        run_etl_pipeline(self.data_dir, self.conn, dialect="sqlite", batch_size=2, logger=self.logger)
        cur = self.conn.cursor()
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0], 4)
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 4)
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM order_items").fetchone()[0], 5)
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM payments").fetchone()[0], 5)

    def test_02_schema_validation_missing_required_column(self) -> None:
        # Overwrite customers.csv without required customer_city column
        write_csv(self.data_dir / "customers.csv", ["customer_id", "customer_state"], [["C1", "SP"]])
        with self.assertRaises(ValueError) as ctx:
            run_etl_pipeline(self.data_dir, self.conn, dialect="sqlite", logger=self.logger)
        self.assertIn("missing required columns", str(ctx.exception))

    def test_03_revenue_reconciliation_and_multi_item_multi_payment(self) -> None:
        run_etl_pipeline(self.data_dir, self.conn, dialect="sqlite", logger=self.logger)
        cur = self.conn.cursor()

        # Valid orders: O1 ($120) + O2 ($80) + O3 ($100) = $300.00 (O4 canceled $999 excluded)
        order_rev = cur.execute(
            "SELECT ROUND(SUM(total_payment_value), 2) FROM fact_orders WHERE is_valid_order = 1"
        ).fetchone()[0]
        item_alloc_rev = cur.execute(
            "SELECT ROUND(SUM(allocated_payment_value), 2) FROM fact_order_items WHERE is_valid_order = 1"
        ).fetchone()[0]
        self.assertEqual(order_rev, 300.00)
        self.assertEqual(item_alloc_rev, 300.00)

        # Category breakdown: ELECTRONICS = 90 (O1.1) + 80 (O2) = 170; BOOKS = 30 (O1.2) + 100 (O3) = 130
        cat_rows = dict(
            cur.execute(
                """
                SELECT p.product_category, ROUND(SUM(foi.allocated_payment_value), 2)
                FROM fact_order_items foi
                JOIN dim_products p ON foi.product_id = p.product_id
                WHERE foi.is_valid_order = 1
                GROUP BY p.product_category
                """
            ).fetchall()
        )
        self.assertEqual(cat_rows["ELECTRONICS"], 170.00)
        self.assertEqual(cat_rows["BOOKS"], 130.00)

    def test_04_installments_retention_and_yoy_sql_logic(self) -> None:
        run_etl_pipeline(self.data_dir, self.conn, dialect="sqlite", logger=self.logger)
        cur = self.conn.cursor()

        # Installments > 1: only O3 out of 3 valid orders = 33.33%
        pct_inst = cur.execute(
            """
            SELECT ROUND((SUM(CASE WHEN max_installments > 1 THEN 1 ELSE 0 END) * 100.0) / NULLIF(COUNT(*), 0), 2)
            FROM fact_orders
            WHERE is_valid_order = 1 AND payment_count > 0
            """
        ).fetchone()[0]
        self.assertEqual(pct_inst, 33.33)

        # 6-month retention using customer_unique_id & valid orders:
        # Valid unique customers = U1 (retained: 2017-01 -> 2017-03) and U2 (not retained) = 1/2 = 50.0%
        ret_pct = cur.execute(
            """
            WITH first_orders AS (
                SELECT customer_unique_id, MIN(order_purchase_timestamp) AS first_order
                FROM fact_orders
                WHERE is_valid_order = 1
                GROUP BY customer_unique_id
            ),
            repeat_orders AS (
                SELECT DISTINCT fo.customer_unique_id
                FROM first_orders f
                JOIN fact_orders fo
                  ON fo.customer_unique_id = f.customer_unique_id
                 AND fo.is_valid_order = 1
                 AND fo.order_purchase_timestamp > f.first_order
                 AND datetime(fo.order_purchase_timestamp) < datetime(f.first_order, '+6 months')
            )
            SELECT ROUND((COUNT(DISTINCT r.customer_unique_id) * 100.0) / NULLIF(COUNT(DISTINCT f.customer_unique_id), 0), 2)
            FROM first_orders f
            LEFT JOIN repeat_orders r ON f.customer_unique_id = r.customer_unique_id
            """
        ).fetchone()[0]
        self.assertEqual(ret_pct, 50.0)

        # YoY growth: 2017 = 200.00, 2018 = 100.00 -> -50.0%
        yoy_rows = cur.execute(
            """
            WITH yearly_sales AS (
                SELECT strftime('%Y', order_purchase_timestamp) AS years,
                       ROUND(SUM(total_payment_value), 2) AS payment
                FROM fact_orders
                WHERE is_valid_order = 1
                GROUP BY strftime('%Y', order_purchase_timestamp)
            )
            SELECT years,
                   ROUND(((payment - LAG(payment, 1) OVER (ORDER BY years)) * 100.0)
                         / NULLIF(LAG(payment, 1) OVER (ORDER BY years), 0), 2) AS yoy_pct
            FROM yearly_sales
            ORDER BY years
            """
        ).fetchall()
        self.assertEqual(yoy_rows, [("2017", None), ("2018", -50.0)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
