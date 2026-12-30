# FastAPI Backend & Materialized Warehouse Guide (Phase 1 & Phase 2)

## 1. Architecture Overview

The backend (`backend/`) decouples data access, caching, security, and business logic from the presentation layer while preserving all existing SQL, ETL, ML, Power BI, and LangGraph components:

- `backend/main.py`: FastAPI application factory, CORS allowlist, `RequestSizeLimitMiddleware`, and exception handlers.
- `backend/core/config.py`: Environment-based `pydantic-settings` configuration (`.env`).
- `backend/core/database.py`: SQLAlchemy `QueuePool` (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`) connecting with least-privilege `ecommerce_readonly` credentials and `SET SESSION max_execution_time`.
- `backend/core/cache.py`: Thread-safe bounded `TTLCache` (`maxsize=256`, `ttl=300s`) with SHA-256 filter-aware keys and explicit invalidation.
- `backend/core/security.py`: 32 KB request-body size limit and per-IP sliding-window rate limiter (`20 req/min` on `/api/v1/ai/query`).
- `backend/queries/analytics_queries.py`: Strictly parameterized (`:param`) SQL queries targeting indexed `wh_*` and `ml_*` tables.
- `backend/services/`: Domain business services (`analytics_service.py`, `ai_service.py`).
- `backend/api/v1/routers/`: Versioned REST endpoints under `/api/v1`.

## 2. Database Optimization Strategy

Original dimensional views (`fact_orders`, `fact_order_items`, `vw_bi_cohort_retention`) recomputed multi-CTE `GROUP BY` aggregations on every query (`11.4s–28.2s`).

- `sql/warehouse_materialized.sql` defines indexed physical warehouse tables (`wh_dim_*`, `wh_fact_orders`, `wh_fact_order_items`, `wh_rfm_customers`, `wh_cohort_retention`) and `wh_refresh_metadata`.
- `scripts/refresh_warehouse.py` atomically swaps staging tables (`CREATE TABLE ..._new` -> `INSERT` -> `RENAME TABLE`) using privileged `DB_USER`/`DB_PASSWORD` credentials, grants `SELECT` to `ecommerce_readonly` (column-level grant on `ml_customer_segments` excluding `customer_unique_id`), and records row counts, revenue checksums, and duration.
- Existing Power BI views (`fact_orders`, `fact_order_items`, `dim_*`, `vw_bi_*`) remain untouched for 100% backward compatibility.

## 3. Running Locally

1. Ensure `.env` has `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_READONLY_USER`, and `DB_READONLY_PASSWORD`.
2. Refresh the materialized warehouse (once after ETL or data updates):
   ```powershell
   .\.venv\Scripts\python.exe scripts\refresh_warehouse.py
   ```
3. Start the FastAPI server:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```
4. Open interactive Swagger documentation at `http://127.0.0.1:8000/docs`.

## 4. API Endpoints (`/api/v1`)

- `GET /api/v1/health` — Database connectivity, cache stats, and warehouse freshness metadata.
- `GET /api/v1/executive/kpis` — Valid orders, unique customers, revenue, AOV, repeat rate, on-time delivery (`start_date`, `end_date`, `state`).
- `GET /api/v1/executive/trends` — Chronological monthly revenue & orders.
- `GET /api/v1/executive/top-categories` — Top `N` product categories by allocated revenue.
- `GET /api/v1/executive/states` — Top `N` customer states by revenue.
- `GET /api/v1/customers/rfm` — Traditional RFM segment summary.
- `GET /api/v1/customers/ml-segments` — K-Means (`K=3`) cluster profiles.
- `GET /api/v1/customers/pca` — Paginated 2D PCA coordinates (`limit`, `offset`, `cluster_id`).
- `GET /api/v1/customers/cohort-retention` — Precomputed monthly cohort retention matrix.
- `GET /api/v1/forecasting/series` — 30-day or 90-day revenue forecasts + category forecasts (`horizon`).
- `GET /api/v1/forecasting/metrics` — Chronological out-of-sample forecast evaluation metrics.
- `GET /api/v1/recommendations` — FP-Growth association rules + popularity fallback (`level`, `source_item`, `limit`).
- `GET /api/v1/sellers/performance` — Top sellers by allocated revenue (`limit`, `state`).
- `GET /api/v1/delivery/sla` — Payment method breakdown and delivery SLA by state.
- `POST /api/v1/ai/query` — LangGraph + SQLGlot Text-to-SQL assistant (rate-limited).
- `GET /api/v1/models/performance` — Saved ML evaluation metrics and dataset summary.

## 5. Testing & Benchmarking

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts\benchmark_migration.py
```

## 6. Known Limitations

- `GROQ_API_KEY` is not configured in `.env`; `/api/v1/ai/query` operates in deterministic offline fallback mode (live Groq integration remains pending key configuration).
- React + TypeScript frontend (`frontend/`) is active on `http://127.0.0.1:5173`; Streamlit has been completely removed.
