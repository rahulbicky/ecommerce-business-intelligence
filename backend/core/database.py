"""
backend/core/database.py
------------------------
SQLAlchemy QueuePool engine and parameterized query execution using
least-privilege read-only MySQL credentials.
"""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import QueuePool

from backend.core.config import get_settings
from backend.core.exceptions import DatabaseUnavailableError


def _serialize_value(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return val


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create a singleton SQLAlchemy Engine with QueuePool for read-only MySQL."""
    settings = get_settings()
    if not settings.DB_READONLY_USER or not settings.DB_READONLY_PASSWORD:
        raise DatabaseUnavailableError(
            "Read-only database credentials (DB_READONLY_USER / DB_READONLY_PASSWORD) are not configured."
        )
    user_enc = quote_plus(settings.DB_READONLY_USER)
    pass_enc = quote_plus(settings.DB_READONLY_PASSWORD)
    url = (
        f"mysql+mysqlconnector://{user_enc}:{pass_enc}"
        f"@{settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}"
    )
    return create_engine(
        url,
        poolclass=QueuePool,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=True,
        future=True,
    )


def execute_query(
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    timeout_ms: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Execute a parameterized read-only SQL query and return list of dicts."""
    settings = get_settings()
    effective_timeout = int(timeout_ms or settings.SQL_QUERY_TIMEOUT_MS)
    try:
        engine = get_engine()
        with engine.connect() as conn:
            try:
                conn.execute(text(f"SET SESSION max_execution_time = {effective_timeout}"))
            except Exception:
                pass
            result = conn.execute(text(sql), params or {})
            cols = list(result.keys())
            return [
                {col: _serialize_value(val) for col, val in zip(cols, row)}
                for row in result.fetchall()
            ]
    except DatabaseUnavailableError:
        raise
    except Exception as exc:
        raise DatabaseUnavailableError(f"Database query failed: {type(exc).__name__}") from exc


def check_database_health() -> Dict[str, Any]:
    """Verify MySQL connectivity and warehouse freshness metadata."""
    rows = execute_query("SELECT 1 AS ok")
    meta = execute_query(
        "SELECT table_name, row_count, checksum_revenue, duration_ms, status, refreshed_at "
        "FROM wh_refresh_metadata ORDER BY table_name"
    )
    return {"connected": bool(rows and rows[0].get("ok") == 1), "warehouse_tables": meta}
