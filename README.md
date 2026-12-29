# AI-Powered E-Commerce Intelligence Platform

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Power BI](https://img.shields.io/badge/Power%20BI-PBIP%20%7C%20TMDL%20%7C%20PBIR-F2C811?logo=powerbi&logoColor=black)](https://powerbi.microsoft.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.69-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-0F172A)](https://www.langchain.com/langgraph)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## 1. Overview
An end-to-end **Data Engineering, SQL Analytics, Machine Learning, Business Intelligence, and Agentic AI** platform built on the authentic **Brazilian E-Commerce Public Dataset by Olist**. It runs locally (`http://localhost:8501` for Streamlit and Power BI Desktop for `PBIP`) and works out-of-the-box without requiring any paid LLM API key.

## 2. Business Problem
E-commerce teams often work with fragmented transactional CSVs where order-level payments and item-level line items have different granularities—causing revenue double-counting, inaccurate retention metrics on order-level customer IDs, and misleading YoY comparisons across partial years.

## 3. Project Objectives
1. Build an **idempotent, schema-validated Python-to-MySQL ETL pipeline** with duplicate and foreign-key integrity gates.
2. Design a **grain-safe MySQL 8.0 dimensional warehouse** (`fact_orders`, `fact_order_items`, `dim_*`) that reconciles item-level revenue to order-level payments to the exact cent.
3. Deliver **23 verified SQL analytics queries**, a **4-page Power BI PBIP dashboard**, and **3 production ML pipelines** (Segmentation, Forecasting, Market Basket).
4. Provide a **7-page Streamlit analytics app** with an optional, security-hardened **LangGraph Text-to-SQL & ML Assistant**.

## 4. Key Features
- **Idempotent ETL (`scripts/load_csv_to_mysql.py`):** Loads `451,535` Olist records across 7 tables with schema checks, FK validation, and `etl_load_log` auditing.
- **Dimensional Warehouse (`sql/warehouse.sql`):** Pre-aggregated `fact_orders`, proportionally allocated `fact_order_items`, contiguous `dim_date` (`774` days), and English category translations.
- **3 ML Pipelines (`ml/`):** K-Means customer segmentation, chronological revenue forecasting, and FP-Growth market basket recommendations persisted to 8 `ml_*` MySQL tables.
- **4-Page Power BI Dashboard (`dashboards/ecommerce_bi.pbip`):** 25 DAX measures, Deep Navy & Orange theme, Import mode.
- **7-Page Streamlit App (`streamlit_app.py`):** Interactive Plotly dashboards + optional LangGraph AI Assistant backed by a read-only MySQL account and SQLGlot AST validation.

## 5. Technology Stack
- **Data Engineering & DB:** Python `3.13`, MySQL `8.0.45`, `mysql-connector-python==26.10.0`, `python-dotenv==1.2.5`
- **Analytics & ML:** `pandas==3.1.2`, `numpy==2.5.5`, `scikit-learn==1.10.0`, `statsmodels==0.15.0`, `mlxtend==0.25.0`, `joblib==1.6.0`, `matplotlib==3.11.2`, `seaborn==0.13.2`
- **BI & Visualization:** Power BI Desktop (`2.161.851.0` PBIP/TMDL/PBIR), `streamlit==1.69.0`, `plotly==7.3.0`
- **Agentic AI & Security:** `langgraph==1.3.6`, `langchain-core==1.9.8`, `langchain-groq==1.2.1`, `sqlglot==30.41.0`

## 6. System Architecture
```mermaid
flowchart LR
    A["Olist CSVs (data/)"] --> B["Idempotent ETL (scripts/load_csv_to_mysql.py)"]
    B --> C["MySQL 8.0 Schema (sql/schema.sql)"]
    C --> D["Dimensional Views (sql/warehouse.sql)"]
    D --> E["ML Pipelines (ml/train_all.py -> ml_* tables)"]
    D --> F["Power BI PBIP (dashboards/ecommerce_bi.pbip)"]
    E --> G["Streamlit App (streamlit_app.py)"]
    D --> G
    G --> H["Optional LangGraph AI (SQLGlot + ecommerce_readonly)"]
```
See [docs/architecture.md](docs/architecture.md) and [docs/data_dictionary.md](docs/data_dictionary.md).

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

## 11. Streamlit Application
Run locally on `http://localhost:8501` (`streamlit_app.py`) with `@st.cache_data(ttl=600)` caching and zero ML retraining on startup:
1. Executive Overview · 2. Customer Intelligence · 3. Revenue Forecasting · 4. Product Recommendations · 5. Seller & Delivery Analytics · 6. Agentic AI Assistant · 7. Model Performance & Info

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
- **Customer Segmentation (`K=3`):** `Silhouette Score = 0.4021`, `Davies-Bouldin Index = 0.8745` (`At-Risk: 68,588`, `High-Value: 23,514`, `Loyal: 2,888`).
- **Revenue Forecasting (Aug 2018 Holdout):** `MovingAverage_7D` best by RMSE (`MAE = 15,375.42`, `RMSE = 20,143.26`, `WAPE = 47.81%`, `sMAPE = 55.99%`); `SARIMAX` best on 3-fold rolling-origin (`RMSE = 13,416.70`, `WAPE = 31.56%`).
- **Market Basket (FP-Growth):** `1` category rule (`HOME_CONFORT -> BED_BATH_TABLE`, Lift `1.1316`) and `39` product rules (top Lift `39.1737`); held-out multi-category `hit_rate_at_5 = 0.0%`.

## 15. Genuine Dashboard Screenshots
- **Power BI Screenshots:** Pending manual capture in [`docs/dashboard_screenshots/`](docs/dashboard_screenshots/README.md) (`executive_overview.png`, `customer_analytics.png`, `product_seller_analytics.png`, `payment_delivery_analytics.png`).
- **Streamlit Screenshots:** App health (`http://localhost:8501/_stcore/health`) and all 7 page modules verified; PNG captures in `docs/dashboard_screenshots/streamlit/` pending manual capture.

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
python -m ml.train_all
```

## 17. Application Execution
```bash
python -m streamlit run streamlit_app.py
```
Open `http://localhost:8501` locally. For Power BI Desktop, open [`dashboards/ecommerce_bi.pbip`](dashboards/ecommerce_bi.pbip) and click **Home $\rightarrow$ Refresh**.

## 18. Automated Testing
```bash
python -m unittest discover -s tests -v
```
All **25 automated tests** pass (ETL, MySQL integration, ML pipelines, SQLGlot security, LLM fallback/mocked Groq, LangGraph routing/memory, and Streamlit page imports).

## 19. Project Structure
```text
├── ai/                  # LangGraph multi-agent system + SQLGlot validator
├── app/                 # Streamlit database, charts, components, and 7 pages
├── dashboards/          # Power BI Project (ecommerce_bi.pbip + theme.json)
├── data/                # Olist CSVs (git-ignored) + download instructions
├── docs/                # Architecture, data dictionary, DAX, AI & Streamlit docs
├── ml/                  # Segmentation, forecasting, market basket & recommender
├── models/              # Serialized joblib models (git-ignored)
├── notebooks/           # 4 executed Jupyter notebooks
├── reports/ml/          # Generated ML figures and metric JSONs
├── scripts/             # Idempotent ETL, PBIP builder, readonly MySQL user setup
├── sql/                 # Schema, warehouse, Power BI views, ML schema, analytics
├── tests/               # 25 automated unit & integration tests
└── streamlit_app.py     # Main Streamlit entrypoint
```

## 20. Known Limitations
- **Historical Dataset Window:** Olist spans `2016-09-04` to `2018-10-17` with sparse 2016 launch months and a sharp drop after `2018-08-31`; forecasts project post-`2018-08-31` historical continuation (high daily volatility, `WAPE = 47.81%`), not live current-year sales.
- **Sparse Multi-Product Baskets:** Only `0.80%` (`785`) of orders span multiple categories, yielding `0.0%` held-out category `Hit Rate@5` and requiring popularity-based fallback.
- **Prophet Compatibility:** `Prophet` is gated behind `ENABLE_PROPHET=1` because `cmdstanpy` requires a local CmdStan C++ toolchain on Windows.
- **Live Cloud LLM:** Tested with mocked Groq and live deterministic fallback; live Groq API calls remain pending a `GROQ_API_KEY` in `.env`.

## 21. Dataset Attribution and Licensing
- **Code License:** MIT License — see [LICENSE](LICENSE).
- **Dataset Attribution:** [Brazilian E-Commerce Public Dataset by Olist (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed under **CC BY-NC-SA 4.0**. Raw CSVs are excluded from Git.
