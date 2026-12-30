"""
backend/core/config.py
----------------------
Environment-based Pydantic v2 configuration for FastAPI.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "E-Commerce Intelligence Platform API"
    APP_VERSION: str = "2.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Read-only MySQL connection for analytics & AI endpoints
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_NAME: str = "ecommerce"
    DB_READONLY_USER: str = "ecommerce_readonly"
    DB_READONLY_PASSWORD: str = ""

    # SQLAlchemy pool settings
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 15
    DB_POOL_RECYCLE: int = 1800
    SQL_QUERY_TIMEOUT_MS: int = 15000

    # CORS & HTTP security
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )
    MAX_REQUEST_BODY_BYTES: int = 32_768  # 32 KB limit for API requests
    AI_RATE_LIMIT_PER_MINUTE: int = 20

    # Caching
    CACHE_TTL_SECONDS: int = 300
    CACHE_MAX_SIZE: int = 256


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
