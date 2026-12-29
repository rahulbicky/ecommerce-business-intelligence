"""
ml/config.py
------------
Central configuration, paths, random seed, and secure MySQL connection helper.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports" / "ml"
FIGURES_DIR = REPORTS_DIR / "figures"
METRICS_DIR = REPORTS_DIR / "metrics"
SQL_DIR = PROJECT_ROOT / "sql"

RANDOM_SEED = 42
MODEL_VERSION = "v1.0.0"


def ensure_directories() -> None:
    for d in (MODELS_DIR, FIGURES_DIR, METRICS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def get_mysql_connection() -> Any:
    import mysql.connector

    load_dotenv(PROJECT_ROOT / ".env")
    password = os.getenv("DB_PASSWORD")
    if not password:
        raise RuntimeError(
            "DB_PASSWORD is not set in .env. Configure .env before running ML pipelines."
        )
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=password,
        database=os.getenv("DB_NAME", "ecommerce"),
    )
