# Architecture, ER Diagram & ETL Documentation

## 1. End-to-End Pipeline Architecture

```mermaid
flowchart LR
    A["Raw CSVs (data/)"] --> B["Python ETL (scripts/load_csv_to_mysql.py)"]
    B --> C["MySQL Operational Schema (sql/schema.sql)"]
    C --> D["Dimensional Views (sql/warehouse.sql)"]
    D --> E["Core & Advanced SQL (sql/queries.sql, sql/analytics_advanced.sql)"]
    E --> F["Notebook Analysis (notebooks/ecommerce_sql_analysis.ipynb)"]
```

> Note: `docs/architecture-diagram.png` is the original conceptual diagram from the initial repository. Power BI dashboards and ML models shown in that conceptual diagram are **not yet implemented** in this foundational phase.

---

## 2. Database Entity-Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    ORDERS ||--|{ PAYMENTS : paid_by
    ORDERS ||--o| DELIVERY : tracked_by
    PRODUCTS ||--o{ ORDER_ITEMS : included_in
    SELLERS ||--o{ ORDER_ITEMS : fulfills

    CUSTOMERS {
        varchar customer_id PK
        varchar customer_unique_id
        varchar customer_zip_code_prefix
        varchar customer_city
        char customer_state
    }
    ORDERS {
        varchar order_id PK
        varchar customer_id FK
        varchar order_status
        datetime order_purchase_timestamp
        datetime order_delivered_customer_date
        datetime order_estimated_delivery_date
    }
    ORDER_ITEMS {
        varchar order_id PK,FK
        int order_item_id PK
        varchar product_id FK
        varchar seller_id FK
        decimal price
        decimal freight_value
    }
    PAYMENTS {
        varchar order_id PK,FK
        int payment_sequential PK
        varchar payment_type
        int payment_installments
        decimal payment_value
    }
    PRODUCTS {
        varchar product_id PK
        varchar product_category
        decimal product_weight_g
    }
    SELLERS {
        varchar seller_id PK
        varchar seller_city
        char seller_state
    }
    DELIVERY {
        varchar order_id PK,FK
        varchar delivery_status
        datetime delivered_customer_date
        datetime estimated_delivery_date
    }
```

---

## 3. ETL Pipeline Design (`scripts/load_csv_to_mysql.py`)

1. **Discovery:** Scans `data/` for either simplified filenames (`customers.csv`, etc.) or official Olist filenames (`olist_customers_dataset.csv`, etc.).
2. **Schema & Type Validation:** Normalizes headers, checks required columns, parses integers, `DECIMAL(12,2)` values, and `DATETIME` timestamps.
3. **Quality Gates:** Rejects and counts duplicate primary keys, missing required fields, negative prices/payments, and orphan foreign keys (parents are loaded before children).
4. **Idempotent Batch Loading:** Uses `INSERT ... ON DUPLICATE KEY UPDATE` (MySQL) or `INSERT OR REPLACE` (SQLite) in batches of 5,000 rows with per-table transaction commit/rollback.
5. **Audit Logging:** Logs structured execution metrics to `logs/etl.log` and the `etl_load_log` table.
