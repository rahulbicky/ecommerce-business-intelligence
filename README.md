# AI-Powered E-Commerce Intelligence Platform

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.170-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19%20%7C%20TypeScript-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Power BI](https://img.shields.io/badge/Power%20BI-PBIP%20%7C%20TMDL%20%7C%20PBIR-F2C811?logo=powerbi&logoColor=black)](https://powerbi.microsoft.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-0F172A)](https://www.langchain.com/langgraph)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## 1. Overview
An end-to-end **Data Engineering, SQL Analytics, Machine Learning, Business Intelligence, FastAPI + React Full-Stack, and Agentic AI** platform built on the authentic **Brazilian E-Commerce Public Dataset by Olist**. It runs locally (`http://127.0.0.1:5173` for React, `http://127.0.0.1:8000/docs` for FastAPI Swagger, and Power BI Desktop for `PBIP`) and works out-of-the-box without requiring any paid LLM API key.

## 2. Business Problem
E-commerce teams often work with fragmented transactional CSVs where order-level payments and item-level line items have different granularities—causing revenue double-counting, inaccurate retention metrics on order-level customer IDs, and misleading YoY comparisons across partial years.

## 3. Project Objectives
1. Build an **idempotent, schema-validated Python-to-MySQL ETL pipeline** with duplicate and foreign-key integrity gates.
2. Design a **grain-safe MySQL 8.0 dimensional warehouse** (`fact_orders`, `fact_order_items`, `dim_*`) that reconciles item-level revenue to order-level payments to the exact cent.
3. Deliver **23 verified SQL analytics queries**, a **4-page Power BI PBIP dashboard**, and **3 production ML pipelines** (Segmentation, Forecasting, Market Basket).
4. Provide a **7-page React + TypeScript + Tailwind CSS dashboard** backed by a **FastAPI + SQLAlchemy** REST API and an optional, security-hardened **LangGraph Text-to-SQL & ML Assistant**.

## 4. Key Features
- **Idempotent ETL (`scripts/load_csv_to_mysql.py`):** Loads `451,535` Olist records across 7 tables with schema checks, FK validation, and `etl_load_log` auditing.
- **Materialized Dimensional Warehouse (`sql/warehouse.sql`, `sql/warehouse_materialized.sql`):** Indexed `wh_fact_orders`, `wh_fact_order_items`, `wh_rfm_customers`, `wh_cohort_retention`, and precomputed `wh_agg_*` rollups with atomic `RENAME TABLE` refreshes (`scripts/refresh_warehouse.py`).
- **FastAPI Backend (`backend/`):** Versioned `/api/v1` REST API with SQLAlchemy `QueuePool`, Pydantic v2 schemas, parameterized SQL, `TTLCache`, CORS, body-size limits, and sliding-window rate limiting.
- **React + TypeScript Frontend (`frontend/`):** Responsive 7-page BI application (Recharts, TanStack Query, Lucide Icons, Light/Dark mode, Deep Navy & Orange theme).
- **3 ML Pipelines (`ml/`):** K-Means customer segmentation, chronological revenue forecasting, and FP-Growth market basket recommendations persisted to 8 `ml_*` MySQL tables.
- **4-Page Power BI Dashboard (`dashboards/ecommerce_bi.pbip`):** 25 DAX measures, Deep Navy & Orange theme, Import mode.

## 5. Technology Stack
- **Backend & API:** Python `3.13`, `FastAPI==0.170.4`, `Uvicorn==0.58.0`, `SQLAlchemy==2.1.10`, `Pydantic v2`, `cachetools==8.0.5`
- **Frontend:** React `19`, TypeScript `5.8`, Vite `7`, Tailwind CSS `4`, Recharts, TanStack Query `5`, Lucide Icons
- **Data Engineering & DB:** MySQL `8.0.45`, `mysql-connector-python==26.10.0`, `python-dotenv==1.2.5`
- **Analytics & ML:** `pandas==3.1.2`, `numpy==2.5.5`, `scikit-learn==1.10.0`, `statsmodels==0.15.0`, `mlxtend==0.25.0`, `joblib==1.6.0`
- **BI & Visualization:** Power BI Desktop (`2.161.851.0` PBIP/TMDL/PBIR)
- **Agentic AI & Security:** `langgraph==1.3.6`, `langchain-core==1.9.8`, `langchain-groq==1.2.1`, `sqlglot==30.41.0`

## 6. System Architecture
```mermaid
flowchart LR
    A["Olist CSVs (data/)"] --> B["Idempotent ETL (scripts/load_csv_to_mysql.py)"]
    B --> C["MySQL 8.0 Operational Tables"]
    C --> D["Views (Power BI) & Materialized wh_* Tables"]
    D --> E["ML Pipelines (ml/train_all.py -> ml_* tables)"]
    D --> F["Power BI PBIP (dashboards/ecommerce_bi.pbip)"]
    E --> G["FastAPI Backend (/api/v1 + TTLCache + QueuePool)"]
    D --> G
    G --> H["React + TypeScript SPA (frontend/)"]
    G --> I["LangGraph AI (SQLGlot + ecommerce_readonly)"]
```
See [docs/architecture.md](docs/architecture.md), [docs/fastapi_backend_guide.md](docs/fastapi_backend_guide.md), [docs/data_dictionary.md](docs/data_dictionary.md), and [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md).

## 7. ETL and Data Warehouse
- `sql/schema.sql`: Normalized `InnoDB` schema with `DECIMAL(12,2)`, `DATETIME`, composite PKs, foreign keys, and indexes.
- `sql/warehouse.sql`: `fact_orders` (`98,207` valid orders), `fact_order_items` (`112,101` valid items with proportional `allocated_payment_value`), `dim_customers`, `dim_products`, `dim_sellers`, and `dim_date`.

## 8. Advanced SQL Analytics
- [sql/queries.sql](sql/queries.sql): 15 fixed core business queries (Basic, Intermediate, Advanced).
- [sql/analytics_advanced.sql](sql/analytics_advanced.sql): 8 extended queries (MoM/YoY growth, `NTILE(5)` RFM segmentation, monthly cohort retention, repeat purchase rate, geographic sales, payment behaviour, delivery SLA, and revenue reconciliation).

## 9. Power BI Dashboards
Open [`dashboards/ecommerce_bi.pbip`](dashboards/ecommerce_bi.pbip) in Power BI Desktop (`Import` mode, 25 DAX measures documented in [docs/dax_measures.md](docs/dax_measures.md) and [docs/powerbi_dashboard_guide.md](docs/powerbi_dashboard_guide.md)):
1. **Executive Overview** · 2. **Customer Analytics** · 3. **Product & Seller Analytics** · 4. **Payment & Delivery Analytics**

## 10. Machine Learning Modules
Run the full ML pipeline via `python -m ml.train_all`:
- **Customer Segmentation (`ml/customer_segmentation.py`):** K-Means (`K=3`, `log1p` + `StandardScaler`, PCA) across `94,990` unique customers.
- **Revenue Forecasting (`ml/revenue_forecasting.py`):** Chronological split (`2017-01-05..2018-07-31` train, `2018-08-01..2018-08-31` test) + 3-fold rolling-origin validation across 5 models.
- **Market Basket & Recommender (`ml/market_basket.py`, `ml/recommendation_engine.py`):** FP-Growth on `98,199` orders with items (`98,207` valid orders minus `8` valid orders without item rows), persisting top `500` frequent itemsets per level (`89` category + `500` product = `589` rows in `ml_frequent_itemsets`) and `40` association rules (`1` category + `39` product) with popularity fallback.

## 11. FastAPI + React Web Application & Performance Benchmarks
- **React Frontend (`frontend/`):** 7 interactive pages (Executive Overview, Customer Intelligence, Revenue Forecasting, Product Recommendations, Seller & Delivery, AI Business Assistant, Model Performance) with loading skeletons, retryable error states, light/dark mode, and collapsible sidebar.
- **Before-vs-After Benchmarks ([report](reports/performance/phase1_phase2_benchmark_report.md)):**

| Workload | Legacy SQL View Median | Uncached API Median / p95 | Cached API Median / p95 |
| :--- | ---: | ---: | ---: |
| Executive KPIs | `11,767.21 ms` | `3.65 ms` / `26.67 ms` | `2.94 ms` / `3.28 ms` |
| Top 10 Categories | `10,000.21 ms` | `4.19 ms` / `13.47 ms` | `2.80 ms` / `4.09 ms` |
| Cohort Retention | `24,379.63 ms` | `6.42 ms` / `8.65 ms` | `4.16 ms` / `5.90 ms` |
| Seller Performance Top 10 | `8,488.10 ms` | `3.78 ms` / `12.68 ms` | `2.85 ms` / `4.26 ms` |

## 12. Optional AI Analytics Assistant
The LangGraph multi-agent workflow ([docs/ai_architecture.md](docs/ai_architecture.md), [docs/ai_security.md](docs/ai_security.md)) connects via a dedicated read-only MySQL user (`ecommerce_readonly`) and validates all generated SQL with **SQLGlot** AST checks (`SELECT`/`WITH` only, `LIMIT 200`, `30s` timeout). Supports **Groq** (`GROQ_API_KEY`), optional **Ollama**, and an explicit **deterministic** analytics fallback when no API key is configured.

## 13. Actual Business Findings
| Metric | Verified MySQL Value |
|---|---|
| **Total Valid Revenue** (`98,207` orders, `94,990` unique customers) | **R$ 15,739,137.01** |
| **Average Order Value (AOV)** | **R$ 160.26** |
| **Allocated Item Revenue** (`112,101` valid items, `3,053` sellers) | **R$ 15,738,221.95** *(0.00 diff vs. orders with items)* |
| **Total Valid Freight** | **R$ 2,241,126.29** |
| **Equivalent-Period YoY Growth** (`Jan 1–Oct 17, 2018 vs. 2017`) | **+81.79%** (`DATE` grain) / **+82.27%** (`17:30:18` timestamp grain) |
| **Repeat Purchase Rate / 6-Month Retention** | **3.04%** (`2,888` repeat customers) / **2.26%** |
| **On-Time Delivery / Avg Delivery Time** | **91.89%** (`8.11%` late) / **12.50 days** |

## 14. Model Evaluation Results
- **Customer Segmentation (`K=3`):** `Silhouette Score = 0.4021`, `Davies-Bouldin Index = 0.8745`, 2D PCA variance `72.16%` (`At-Risk Customers: 68,588`, `Recent Customers: 23,514`, `Loyal Customers: 2,888`).
- **Revenue Forecasting (Cutoff `2018-08-22`, excluding `Aug 25–31` wind-down cliff):**
  - *Daily 3-Fold Rolling-Origin:* **`SARIMAX(1,1,1)(1,1,1,7)`** best (`MAE = 6,675.68`, `RMSE = 8,326.69`, `WAPE = 19.48%`, `sMAPE = 20.41%`).
  - *Weekly 4-Week Holdout:* **`Naive_Weekly`** best (`MAE = 31,729.38`, `RMSE = 40,697.08`, `WAPE = 10.48%`, `sMAPE = 10.70%`).
  - *Preserved Full-Holdout Reference (`2018-08-01..2018-08-31`):* `MovingAverage_7D` (`WAPE = 47.81%`).
- **Market Basket & Recommendations (`317` bidirectional held-out queries):**
  - `Association Rules Only`: `Hit Rate@5 = 0.00%`, `Rule Catalog Coverage = 0.0%` (`1/74 = 1.35%` on full data: `HOME_CONFORT -> BED_BATH_TABLE`, Lift `1.1316`).
  - `Rules + Popularity Fallback` & `Popularity Baseline`: **`Hit Rate@5 = 38.80%`**, `Precision@5 = 7.82%`, `Recall@5 = 38.17%`, `Recommendation Availability = 100.0%`.

## 15. Genuine Dashboard Screenshots
- **Power BI & React Screenshots:** Pending manual capture in [`docs/dashboard_screenshots/`](docs/dashboard_screenshots/README.md) (live Chrome remote debugging was unavailable during automated verification; FastAPI + React HTTP endpoints and Vitest component tests are verified).

## 16. Installation and Setup
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # configure MySQL root + readonly credentials (and optional GROQ_API_KEY)
mysql -u root -p < sql/schema.sql
mysql -u root -p < sql/warehouse.sql
mysql -u root -p < sql/powerbi_views.sql
mysql -u root -p < sql/ml_schema.sql
python scripts/load_csv_to_mysql.py
python scripts/setup_readonly_user.py
python scripts/refresh_warehouse.py
python -m ml.train_all
cd frontend && npm install
```

## 17. Application Execution
Start both FastAPI (`http://127.0.0.1:8000/docs`) and React (`http://127.0.0.1:5173`) using the Windows startup script:
```powershell
.\scripts\start_app.ps1
```
Or run them manually in two terminals (`uvicorn backend.main:app --host 127.0.0.1 --port 8000` and `cd frontend && npm run dev`). For Power BI Desktop, open [`dashboards/ecommerce_bi.pbip`](dashboards/ecommerce_bi.pbip) and click **Home $\rightarrow$ Refresh**.

## 18. Automated Testing
```bash
.\.venv\Scripts\python.exe -m pytest -v
cd frontend && npm run lint && npm test && npm run build
```

## 19. Project Structure
```text
├── ai/                  # LangGraph multi-agent system + SQLGlot validator
├── backend/             # FastAPI routers, services, schemas, SQLAlchemy pool, TTLCache
├── dashboards/          # Power BI Project (ecommerce_bi.pbip + theme.json)
├── data/                # Olist CSVs (git-ignored) + download instructions
├── docs/                # Architecture, data dictionary, DAX, FastAPI & Interview guides
├── frontend/            # React + TypeScript + Vite + Tailwind + Recharts SPA
├── ml/                  # Segmentation, forecasting, market basket & recommender
├── models/              # Serialized joblib models (git-ignored)
├── notebooks/           # 4 executed Jupyter notebooks
├── reports/             # ML figures/metrics and before-vs-after performance reports
├── scripts/             # ETL, warehouse refresh, benchmarks, PowerShell startup
├── sql/                 # Operational schema, views, materialized wh_* tables, ML schema
└── tests/               # Backend API, ETL, MySQL, ML, and AI security tests
```

## 20. Known Limitations
- **Historical Dataset Window:** Olist spans `2016-09-04` to `2018-10-17` with sparse 2016 launch months and an 88.2% wind-down drop during `2018-08-25..2018-08-31`; forecasting uses a `2018-08-22` cutoff and demonstrates post-cutoff historical continuation, not live market predictions.
- **Sparse Multi-Product Baskets:** Only `0.80%` (`785`) of orders span multiple categories, so popularity fallback drives recommendation coverage (`38.80%` Hit Rate@5).
- **Prophet Compatibility:** `Prophet` is gated behind `ENABLE_PROPHET=1` because `cmdstanpy` requires a local CmdStan C++ toolchain on Windows.
- **Live Cloud LLM:** Live Groq (`openai/gpt-oss-20b`) integration, template-first SQL routing (`~1.8s` uncached / `~1.8 ms` cached), and deterministic offline fallback are verified; greetings and blocked requests execute locally via the router (`7–12 ms`, `0` LLM calls).

## 21. Dataset Attribution and Licensing
- **Code License:** MIT License — see [LICENSE](LICENSE).
- **Dataset Attribution:** [Brazilian E-Commerce Public Dataset by Olist (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed under **CC BY-NC-SA 4.0**. Raw CSVs are excluded from Git.
