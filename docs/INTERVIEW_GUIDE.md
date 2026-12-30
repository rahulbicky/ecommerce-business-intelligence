# Technical Interview Guide — AI-Powered E-Commerce Intelligence Platform

## 1. Project Summary (30-Second Pitch)

I built an end-to-end **E-Commerce Intelligence Platform** on the **Brazilian Olist Public Dataset** (`98,207` valid orders, `94,990` unique customers, `R$ 15.74M` revenue). It ingests raw CSVs via an idempotent Python ETL pipeline into a **MySQL 8.0** star-schema warehouse, runs **K-Means clustering**, **time-series forecasting**, and **FP-Growth market basket analysis**, and serves a **FastAPI + React + TypeScript** web application alongside a **4-page Power BI** report and a **LangGraph Text-to-SQL assistant** secured with **SQLGlot AST validation**.

---

## 2. Business Problem & Solution

- **Business Problem:** E-commerce teams struggle with slow operational queries, payment double-counting when joining order items with multi-payment orders, low customer retention (`3.04%` repeat purchase rate), and fragmented BI/ML workflows.
- **Solution:**
  1. **Grain-Safe Warehouse:** Separated order-level (`wh_fact_orders`) and item-level (`wh_fact_order_items`) tables using proportional payment allocation so item sums reconcile to order revenue (`R$ 15,738,221.95` vs `R$ 15,739,137.01`).
  2. **Performance Engineering:** Materialized slow SQL views (`11s–28s`) into indexed `wh_*` and `wh_agg_*` rollup tables + SQLAlchemy `QueuePool` + `TTLCache`, cutting cached API response times to `< 10 ms`.
  3. **Full-Stack Delivery:** Replaced a tightly coupled Streamlit prototype with a typed **FastAPI** REST API and a **React + TypeScript + Tailwind + Recharts** frontend.

---

## 3. Key Technical Decisions & Why

1. **Why Materialized Tables + Atomic `RENAME TABLE` Swaps instead of SQL Views?**
   - Legacy multi-CTE views (`fact_orders`, `vw_bi_cohort_retention`) took `9.8s–22.7s` per request.
   - `scripts/refresh_warehouse.py` populates `*_new` staging tables and atomically swaps them with `RENAME TABLE`, keeping Power BI views intact while giving the API sub-second indexed reads.
2. **Why FastAPI + React instead of Streamlit?**
   - Streamlit re-runs the Python script on every widget interaction and coupled SQL directly inside UI pages. FastAPI + Pydantic v2 enforces strict schemas, parameterized SQL, connection pooling, CORS, rate limiting, and independent component loading via TanStack Query.
3. **Why SQLGlot AST Validation + Read-Only MySQL User for AI?**
   - Relying on LLM prompts alone is unsafe. Every generated query passes through `ai/sql_validator.py` (SQLGlot AST allowlist of `SELECT`/CTEs and 16 approved tables/views) AND executes under a least-privilege `ecommerce_readonly` MySQL account with `max_execution_time`.

---

## 4. Challenges Faced & How They Were Solved

- **Challenge 1 — Payment Double-Counting:** Orders with multiple items and multiple payment rows inflated revenue when joined naively. *Fix:* Pre-aggregated payments at `order_id` grain and allocated payments proportionally by `(price + freight_value)`.
- **Challenge 2 — Sparse Market Basket Data:** Only `0.80%` of Olist orders span multiple product categories (`0.0%` held-out category Hit Rate@5). *Fix:* Transparently documented the limitation and implemented a popularity-based fallback in `ml_product_recommendations`.
- **Challenge 3 — Historical Dataset Cutoff & High Daily Forecast Variance:** Olist data ends in Oct 2018. *Fix:* Used chronological splits, labeled forecasts as post-`2018-08-31` historical projections, and compared against naive/moving-average baselines honestly.

---

## 5. Common Interview Questions & Answers

**Q1: How did you prevent SQL injection in both the REST API and the AI Text-to-SQL assistant?**
- *REST API:* All queries in `backend/queries/analytics_queries.py` use SQLAlchemy `:param` bind parameters and Pydantic v2 regex/range validation.
- *AI Assistant:* SQLGlot parses the SQL into an AST, rejects multi-statements, DML/DDL (`INSERT`, `DROP`, `ALTER`), system schemas (`mysql`, `information_schema`), and unapproved tables, and executes via `ecommerce_readonly`.

**Q2: How did you verify that warehouse optimization didn't change business numbers?**
- `scripts/refresh_warehouse.py` computes revenue checksums on every refresh, and `tests/test_backend_api.py` (`test_executive_kpis_parity`) asserts exact parity against the MySQL benchmarks (`98,207` orders, `94,990` customers, `R$ 15,739,137.01`).

**Q3: Why not use Redis for caching?**
- At `~451k` source rows and single-instance deployment, an in-process thread-safe `TTLCache` (`maxsize=256`, `ttl=300s`) delivers `~3 ms` cached responses with zero extra infrastructure. Redis would only be justified for multi-worker horizontal scaling.
