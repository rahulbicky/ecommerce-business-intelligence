# E-Commerce Intelligence Platform (MySQL + Python + Power BI)

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Power BI](https://img.shields.io/badge/Power%20BI-PBIP%20%7C%20TMDL%20%7C%20PBIR-F2C811?logo=powerbi&logoColor=black)](https://powerbi.microsoft.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An end-to-end **Data Engineering, SQL Analytics, and Business Intelligence** platform built on the authentic **Brazilian E-Commerce Public Dataset by Olist**. It transforms raw transactional CSVs into a normalized MySQL 8.0 database, a grain-safe dimensional warehouse layer, verified SQL/Python analytics, and a 4-page Power BI Project (`PBIP`).

> **Project Scope & Honesty Note:** All data engineering, MySQL warehouse views, 23 SQL queries, Jupyter notebook visualizations, 25 DAX measures, and 7 automated tests are implemented and verified. **Machine Learning and AI Agent features are not yet implemented** and are listed strictly as future enhancement opportunities.

---

## 1. Business Problem & Objectives

E-commerce teams often struggle with disconnected transactional files where order-level payments and item-level line items have different granularities—leading to revenue double-counting, broken retention calculations using order-level customer IDs, and misleading YoY comparisons across partial years.

**Objectives:**
1. Build an **idempotent, schema-validated ETL pipeline** with duplicate detection and foreign-key integrity gates.
2. Design a **grain-safe MySQL 8.0 dimensional layer** (`fact_orders`, `fact_order_items`, `dim_*`) that reconciles item-level category/seller revenue to order-level payments to the exact cent.
3. Deliver **core & advanced SQL analytics** (MoM/YoY growth, RFM segmentation, monthly cohort retention, historical spend, payment & delivery SLA).
4. Provide an **interactive 4-page Power BI dashboard** (`Import` mode, Deep Navy & Orange theme) backed by verified DAX measures.

---

## 2. Dataset Description

- **Source & Attribution:** [Brazilian E-Commerce Public Dataset by Olist (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (licensed under CC BY-NC-SA 4.0 by Olist; raw CSVs are excluded from Git via `.gitignore`).
- **Date Range:** `2016-09-04 21:15:19` to `2018-10-17 17:30:18`
- **Loaded Records (`451,535` total across 7 loaded tables):**
  - `customers` (`99,441`), `orders` (`99,441`), `order_items` (`112,650`), `payments` (`103,886`), `products` (`32,951`), `sellers` (`3,095`), `category_translation` (`71` English category mappings).

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **ETL & Data Quality** | Python `3.13`, `csv`, `decimal`, `logging`, `python-dotenv==1.2.5` |
| **Database & Warehouse** | MySQL `8.0.45` (`InnoDB`, `DECIMAL(12,2)`, `DATETIME`, composite PKs, FKs, indexes, SQL Views) |
| **Analytics & Notebooks** | SQL (CTEs, Window Functions, `NTILE`, `LAG`), `pandas==3.1.2`, `numpy==2.5.5`, `matplotlib==3.11.2`, `seaborn==0.13.2`, `jupyter==1.1.1` |
| **Business Intelligence** | Power BI Desktop (`2.161.851.0`), PBIP (TMDL + PBIR), DAX (`25` measures), Import Mode |
| **Testing** | Python `unittest` (MySQL integration + SQLite deterministic fixture suite) |

---

## 4. System Architecture

```mermaid
flowchart LR
    A["Olist CSVs (data/)"] --> B["Idempotent Python ETL (scripts/load_csv_to_mysql.py)"]
    B --> C["MySQL 8.0 Operational Schema (sql/schema.sql)"]
    C --> D["Dimensional Views (sql/warehouse.sql & sql/powerbi_views.sql)"]
    D --> E["SQL Analytics (sql/queries.sql & sql/analytics_advanced.sql)"]
    D --> F["Jupyter Notebook (notebooks/ecommerce_sql_analysis.ipynb)"]
    D --> G["Power BI Project (dashboards/ecommerce_bi.pbip)"]
```

See [docs/architecture.md](docs/architecture.md) for the full Database ER Diagram and [docs/data_dictionary.md](docs/data_dictionary.md) for table grains and business metric definitions.

---

## 5. ETL Pipeline, Warehouse & Advanced SQL

- **ETL (`scripts/load_csv_to_mysql.py`):** Auto-discovers official Olist or simplified CSV names, normalizes headers, enforces required columns/types, rejects duplicate PKs and orphan FKs, batch-upserts (`ON DUPLICATE KEY UPDATE`), rolls back on failure, and logs runs to `etl_load_log`.
- **Dimensional Warehouse (`sql/warehouse.sql`):**
  - `fact_orders` (1 row per `order_id`), `fact_order_items` (1 row per `(order_id, order_item_id)` with proportional `allocated_payment_value`), `dim_customers`, `dim_products` (with English category translations), `dim_sellers`, and a contiguous `774`-day `dim_date` spine.
- **SQL Analytics (`sql/queries.sql` & `sql/analytics_advanced.sql`):**
  - 15 core business queries (fixed for multi-item payment double-counting, `max_installments > 1`, YTD partitioning, and `customer_unique_id` retention) + 8 advanced queries (MoM/YoY growth, `NTILE(5)` RFM segmentation, monthly cohort retention matrix, repeat purchase rate, geographic sales, payment behaviour, delivery SLA, and revenue reconciliation).

---

## 6. Power BI Dashboard & Verified KPIs

Open [`dashboards/ecommerce_bi.pbip`](dashboards/ecommerce_bi.pbip) in Power BI Desktop (`Import` mode, Deep Navy `#0F172A` / Orange `#FF7900` theme):
1. **Executive Overview:** Total Revenue, Valid Orders, Unique Customers, AOV, Equivalent-Period YoY Growth (`DATE` grain), Monthly Revenue/Order Trends, Categories & States by Revenue, Year/State dropdown slicers.
2. **Customer Analytics:** Repeat Customers, Repeat Purchase Rate, Historical Avg Spend / Customer, Avg Cohort Retention, RFM Segmentation (`94,990` customers), Unique Customers by State, Monthly Cohort Retention Matrix, RFM Customer Table.
3. **Product & Seller Analytics:** Allocated Item Revenue, Valid Items Sold, Active Sellers, Categories & Sellers by Revenue, Units Sold, Category Revenue & Freight Summary.
4. **Payment & Delivery Analytics:** Installment Order %, Avg Delivery Days, Late Delivery Rate, On-Time Delivery Rate, Payment Method Donut, Installment Distribution, Late Delivery by State, Avg Delivery Days Trend.

### Verified Benchmarks (MySQL Ground Truth)
| KPI | Verified Value |
|---|---|
| **Total Valid Revenue** (`98,207` orders, `94,990` customers) | **R$ 15,739,137.01** |
| **Average Order Value (AOV)** | **R$ 160.26** |
| **Allocated Item Revenue** (`112,101` valid items, `3,053` sellers) | **R$ 15,738,221.95** *(0.00 diff vs. orders with items)* |
| **Total Valid Freight** | **R$ 2,241,126.29** |
| **Equivalent-Period YoY Growth** (`Jan 1 – Oct 17, 2018 vs. 2017`) | **+81.79%** (`DATE` grain) / **+82.27%** (`17:30:18` timestamp grain) |
| **Repeat Purchase Rate / 6-Month Retention** | **3.04%** (`2,888` repeat customers) / **2.26%** |
| **Historical Avg Spend per Customer** | **R$ 165.69** *(not predictive CLV)* |
| **RFM Segments** (`94,990` total) | At Risk `37,996` · Recent `34,464` · Loyal `17,985` · Hibernating `3,532` · Champions `1,013` |
| **Installment Orders (`> 1`) / Avg Delivery / Late Rate** | **51.51%** / **12.50 days** / **8.11%** (`91.89%` on-time) |

See [docs/dax_measures.md](docs/dax_measures.md) and [docs/powerbi_dashboard_guide.md](docs/powerbi_dashboard_guide.md) for all 25 DAX measures and model relationships.

---

## 7. Dashboard Screenshots

Screenshots directory: [`docs/dashboard_screenshots/`](docs/dashboard_screenshots/)
- *Pending capture:* Export PNG screenshots of the 4 refreshed pages from Power BI Desktop into `docs/dashboard_screenshots/` (`01_executive_overview.png`, `02_customer_analytics.png`, `03_product_seller_analytics.png`, `04_payment_delivery_analytics.png`).

---

## 8. Setup, Execution & Testing

```bash
# 1. Create virtual environment and install pinned dependencies
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Configure MySQL credentials (never commit .env)
cp .env.example .env

# 3. Download Olist CSVs into data/ (see data/README.md), then initialize MySQL
mysql -u root -p < sql/schema.sql
mysql -u root -p < sql/warehouse.sql
mysql -u root -p < sql/powerbi_views.sql

# 4. Run idempotent ETL pipeline
python scripts/load_csv_to_mysql.py

# 5. Run all automated tests (MySQL integration + synthetic ETL/SQL fixtures)
python -m unittest discover -s tests -v
```

### Power BI Desktop Connection & Refresh
1. Open [`dashboards/ecommerce_bi.pbip`](dashboards/ecommerce_bi.pbip) in **Power BI Desktop (`2.161+`)**.
2. Click **Home $\rightarrow$ Refresh** (using your local MySQL `root` credentials if prompted). All 9 MySQL tables/views load in **Import mode** via independent `SELECT * FROM ...` queries.
3. Save (`Ctrl+S`) to persist the refreshed cache locally (`dashboards/**/.pbi/localSettings.json` is git-ignored).

**Latest Verified Test Run:** `7/7` tests passing (`TestMySQLIntegration` + `TestEcommercePipelineAndSQL`).

---

## 9. Repository Structure

```text
.
├── data/                        # Raw Olist CSVs (git-ignored) + download README
├── dashboards/
│   ├── ecommerce_bi.pbip        # Power BI Project (TMDL + PBIR, Import mode)
│   └── theme.json               # Deep Navy & Orange Power BI theme
├── docs/
│   ├── architecture.md          # System architecture, ER diagram & ETL docs
│   ├── data_dictionary.md       # Table grains, columns & KPI definitions
│   ├── dax_measures.md          # 25 verified DAX measures
│   ├── powerbi_dashboard_guide.md
│   └── dashboard_screenshots/   # Exported Power BI PNGs (pending capture)
├── notebooks/
│   └── ecommerce_sql_analysis.ipynb  # Executed notebook with saved outputs/charts
├── scripts/
│   ├── load_csv_to_mysql.py     # Idempotent ETL with validation & logging
│   └── build_pbip.py            # Reproducible PBIP generator
├── sql/
│   ├── schema.sql               # MySQL 8.0 DDL (PKs, FKs, indexes)
│   ├── warehouse.sql            # Dimensional views (facts & dims)
│   ├── powerbi_views.sql        # RFM & Cohort BI views
│   ├── queries.sql              # 15 core business queries
│   └── analytics_advanced.sql   # Extended SQL analytics
├── tests/
│   ├── test_pipeline_and_sql.py # Deterministic synthetic fixture tests
│   └── test_mysql_integration.py# Live MySQL integration & reconciliation tests
├── .env.example
├── .gitignore
├── LICENSE
└── requirements.txt
```

---

## 10. Future AI / ML Opportunities *(Not Yet Implemented)*

- **Customer Segmentation (K-Means):** Unsupervised clustering on scaled RFM features validated with Silhouette Score.
- **Demand Forecasting:** Chronological time-series forecasting (SARIMAX / Prophet) on monthly category revenue.
- **Market Basket Analysis:** Association rules (FP-Growth) on multi-item orders (`order_items`) to identify cross-sell bundles.
- **Natural-Language BI Q&A:** Read-only SQL agent over the dimensional warehouse views.
