"""
load_csv_to_mysql.py
--------------------
Production-quality, idempotent ETL pipeline for the E-Commerce Intelligence
Platform. Discovers CSVs (supporting both simplified and official Olist
filenames), validates schemas, cleans/transforms values, checks duplicate keys
and foreign-key integrity, and batch-loads into MySQL (or SQLite for local
testing) with transaction rollback and structured audit logging.

Usage:
    1. Copy `.env.example` to `.env` and fill in your MySQL credentials.
    2. Place raw CSV files inside `data/` (see `data/README.md`).
    3. Run:  python scripts/load_csv_to_mysql.py
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import sqlite3
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

# ---------------------------------------------------------------------------
# Logging Configuration
# ---------------------------------------------------------------------------

def setup_logging(log_file: Optional[Path] = None) -> logging.Logger:
    logger = logging.getLogger("ecommerce_etl")
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


# ---------------------------------------------------------------------------
# Environment Loading (uses python-dotenv if available, else safe fallback)
# ---------------------------------------------------------------------------

def load_env_file(env_path: Path) -> None:
    try:
        from dotenv import load_dotenv  # type: ignore
        load_dotenv(dotenv_path=env_path)
        return
    except ImportError:
        pass

    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


# ---------------------------------------------------------------------------
# Table Specifications & Aliases
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TableSpec:
    name: str
    file_aliases: Tuple[str, ...]
    columns: Tuple[str, ...]
    primary_key: Tuple[str, ...]
    required_columns: Tuple[str, ...]
    int_columns: Tuple[str, ...] = ()
    decimal_columns: Tuple[str, ...] = ()
    datetime_columns: Tuple[str, ...] = ()
    upper_columns: Tuple[str, ...] = ()
    defaults: Dict[str, Any] = field(default_factory=dict)
    foreign_keys: Dict[str, str] = field(default_factory=dict)  # col -> parent_table


COLUMN_ALIASES: Dict[str, str] = {
    "product_category_name": "product_category",
    "product_name_lenght": "product_name_length",
    "product_description_lenght": "product_description_length",
    "order_delivered_carrier_date": "order_delivered_carrier_date",
}

# Load order respects foreign-key dependencies (parents before children)
TABLE_SPECS: Tuple[TableSpec, ...] = (
    TableSpec(
        name="customers",
        file_aliases=("customers.csv", "olist_customers_dataset.csv"),
        columns=(
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
        primary_key=("customer_id",),
        required_columns=("customer_id", "customer_city", "customer_state"),
        upper_columns=("customer_state",),
    ),
    TableSpec(
        name="products",
        file_aliases=("products.csv", "olist_products_dataset.csv"),
        columns=(
            "product_id",
            "product_category",
            "product_name_length",
            "product_description_length",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        primary_key=("product_id",),
        required_columns=("product_id",),
        int_columns=("product_name_length", "product_description_length", "product_photos_qty"),
        decimal_columns=("product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"),
    ),
    TableSpec(
        name="category_translation",
        file_aliases=("product_category_name_translation.csv", "category_translation.csv"),
        columns=("product_category", "product_category_name_english"),
        primary_key=("product_category",),
        required_columns=("product_category", "product_category_name_english"),
    ),
    TableSpec(
        name="sellers",
        file_aliases=("sellers.csv", "olist_sellers_dataset.csv"),
        columns=(
            "seller_id",
            "seller_zip_code_prefix",
            "seller_city",
            "seller_state",
        ),
        primary_key=("seller_id",),
        required_columns=("seller_id", "seller_city", "seller_state"),
        upper_columns=("seller_state",),
    ),
    TableSpec(
        name="orders",
        file_aliases=("orders.csv", "olist_orders_dataset.csv"),
        columns=(
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
        primary_key=("order_id",),
        required_columns=("order_id", "customer_id", "order_status", "order_purchase_timestamp"),
        datetime_columns=(
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
        foreign_keys={"customer_id": "customers"},
    ),
    TableSpec(
        name="order_items",
        file_aliases=("order_items.csv", "olist_order_items_dataset.csv"),
        columns=(
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ),
        primary_key=("order_id", "order_item_id"),
        required_columns=("order_id", "order_item_id", "product_id", "seller_id", "price"),
        int_columns=("order_item_id",),
        decimal_columns=("price", "freight_value"),
        datetime_columns=("shipping_limit_date",),
        defaults={"freight_value": "0.00"},
        foreign_keys={"order_id": "orders", "product_id": "products", "seller_id": "sellers"},
    ),
    TableSpec(
        name="payments",
        file_aliases=("payments.csv", "olist_order_payments_dataset.csv"),
        columns=(
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ),
        primary_key=("order_id", "payment_sequential"),
        required_columns=("order_id", "payment_sequential", "payment_type", "payment_value"),
        int_columns=("payment_sequential", "payment_installments"),
        decimal_columns=("payment_value",),
        defaults={"payment_sequential": 1, "payment_installments": 1},
        foreign_keys={"order_id": "orders"},
    ),
    TableSpec(
        name="delivery",
        file_aliases=("delivery.csv",),
        columns=(
            "order_id",
            "delivery_status",
            "delivered_carrier_date",
            "delivered_customer_date",
            "estimated_delivery_date",
        ),
        primary_key=("order_id",),
        required_columns=("order_id",),
        datetime_columns=("delivered_carrier_date", "delivered_customer_date", "estimated_delivery_date"),
        foreign_keys={"order_id": "orders"},
    ),
)


# ---------------------------------------------------------------------------
# Parsing & Cleaning Helpers
# ---------------------------------------------------------------------------

def normalize_header(col: str) -> str:
    cleaned = col.strip().replace(" ", "_").replace("-", "_").replace(".", "_")
    return COLUMN_ALIASES.get(cleaned, cleaned)


def parse_int(value: Optional[str]) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def parse_decimal(value: Optional[str]) -> Optional[str]:
    if value is None or value == "":
        return None
    try:
        d = Decimal(str(value)).quantize(Decimal("0.01"))
        return str(d)
    except (InvalidOperation, ValueError):
        return None


DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
)


def parse_datetime(value: Optional[str]) -> Optional[str]:
    if value is None or value == "":
        return None
    text = value.strip()
    for fmt in DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return None


def discover_csv_files(data_dir: Path) -> Dict[str, Path]:
    """Discover available CSV files in `data_dir` mapped by logical table name."""
    discovered: Dict[str, Path] = {}
    if not data_dir.exists():
        return discovered

    for spec in TABLE_SPECS:
        for alias in spec.file_aliases:
            candidate = data_dir / alias
            if candidate.is_file():
                discovered[spec.name] = candidate
                break
    return discovered


@dataclass
class ValidationResult:
    table_name: str
    rows_read: int = 0
    rows_valid: int = 0
    rows_duplicate_pk: int = 0
    rows_missing_required: int = 0
    rows_invalid_type: int = 0
    rows_fk_orphan: int = 0
    valid_rows: List[Tuple[Any, ...]] = field(default_factory=list)
    pk_values: Set[Any] = field(default_factory=set)


def validate_and_transform_csv(
    csv_path: Path,
    spec: TableSpec,
    parent_pks: Dict[str, Set[Any]],
    logger: logging.Logger,
) -> ValidationResult:
    """Read, normalize, validate, deduplicate, and FK-check a CSV file."""
    result = ValidationResult(table_name=spec.name)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"CSV file '{csv_path}' has no header row.")

        normalized_headers = [normalize_header(h) for h in reader.fieldnames]
        header_map = dict(zip(reader.fieldnames, normalized_headers))

        missing_req_cols = [c for c in spec.required_columns if c not in normalized_headers]
        if missing_req_cols:
            raise ValueError(
                f"Schema validation failed for '{csv_path.name}': "
                f"missing required columns {missing_req_cols}"
            )

        seen_pks: Set[Tuple[Any, ...]] = set()

        for raw_row in reader:
            result.rows_read += 1
            row: Dict[str, Any] = {col: None for col in spec.columns}

            for orig_col, val in raw_row.items():
                norm_col = header_map.get(orig_col)
                if norm_col in row:
                    cleaned = val.strip() if isinstance(val, str) else val
                    row[norm_col] = cleaned if cleaned != "" else None

            # Apply defaults
            for col, default_val in spec.defaults.items():
                if row.get(col) is None:
                    row[col] = default_val

            # Uppercase normalization (e.g., state codes)
            for col in spec.upper_columns:
                if row.get(col) is not None:
                    row[col] = str(row[col]).upper()[:2]

            # Type conversions
            type_failed = False
            for col in spec.int_columns:
                if row[col] is not None:
                    parsed = parse_int(str(row[col]))
                    if parsed is None:
                        type_failed = True
                        break
                    row[col] = parsed

            if not type_failed:
                for col in spec.decimal_columns:
                    if row[col] is not None:
                        parsed = parse_decimal(str(row[col]))
                        if parsed is None:
                            type_failed = True
                            break
                        row[col] = parsed

            if not type_failed:
                for col in spec.datetime_columns:
                    if row[col] is not None:
                        parsed = parse_datetime(str(row[col]))
                        if parsed is None:
                            type_failed = True
                            break
                        row[col] = parsed

            if type_failed:
                result.rows_invalid_type += 1
                continue

            # Required / non-null validation
            if any(row[col] is None for col in spec.required_columns):
                result.rows_missing_required += 1
                continue

            # Non-negative monetary validation for prices & payments
            if spec.name == "order_items" and Decimal(row["price"]) < 0:
                result.rows_invalid_type += 1
                continue
            if spec.name == "payments" and Decimal(row["payment_value"]) < 0:
                result.rows_invalid_type += 1
                continue

            # Duplicate primary-key check
            pk_tuple = tuple(row[k] for k in spec.primary_key)
            if pk_tuple in seen_pks:
                result.rows_duplicate_pk += 1
                continue
            seen_pks.add(pk_tuple)

            # Foreign-key integrity check against loaded parents
            fk_failed = False
            for fk_col, parent_table in spec.foreign_keys.items():
                if parent_table in parent_pks and row[fk_col] not in parent_pks[parent_table]:
                    fk_failed = True
                    break
            if fk_failed:
                result.rows_fk_orphan += 1
                continue

            result.valid_rows.append(tuple(row[col] for col in spec.columns))
            if len(spec.primary_key) == 1:
                result.pk_values.add(pk_tuple[0])
            else:
                result.pk_values.add(pk_tuple)

    result.rows_valid = len(result.valid_rows)
    if result.rows_duplicate_pk or result.rows_missing_required or result.rows_invalid_type or result.rows_fk_orphan:
        logger.warning(
            "[%s] Quality issues — duplicates=%d, missing_required=%d, invalid_types=%d, fk_orphans=%d",
            spec.name,
            result.rows_duplicate_pk,
            result.rows_missing_required,
            result.rows_invalid_type,
            result.rows_fk_orphan,
        )
    return result


# ---------------------------------------------------------------------------
# Database Loading (MySQL & SQLite Support)
# ---------------------------------------------------------------------------

def chunked(rows: Sequence[Tuple[Any, ...]], size: int) -> Iterable[Sequence[Tuple[Any, ...]]]:
    for idx in range(0, len(rows), size):
        yield rows[idx : idx + size]


def build_upsert_sql(spec: TableSpec, dialect: str) -> str:
    cols = ", ".join(spec.columns)
    if dialect == "mysql":
        placeholders = ", ".join(["%s"] * len(spec.columns))
        non_pk_cols = [c for c in spec.columns if c not in spec.primary_key]
        if non_pk_cols:
            updates = ", ".join(f"{c} = VALUES({c})" for c in non_pk_cols)
        else:
            updates = f"{spec.primary_key[0]} = VALUES({spec.primary_key[0]})"
        return f"INSERT INTO {spec.name} ({cols}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"
    if dialect == "sqlite":
        placeholders = ", ".join(["?"] * len(spec.columns))
        return f"INSERT OR REPLACE INTO {spec.name} ({cols}) VALUES ({placeholders})"
    raise ValueError(f"Unsupported dialect: {dialect}")


def log_etl_run(
    cursor: Any,
    dialect: str,
    run_id: str,
    table_name: str,
    started_at: str,
    finished_at: str,
    status: str,
    rows_read: int,
    rows_loaded: int,
    rows_rejected: int,
    message: str,
) -> None:
    ph = "%s" if dialect == "mysql" else "?"
    sql = (
        f"INSERT INTO etl_load_log "
        f"(run_id, table_name, started_at, finished_at, status, rows_read, rows_loaded, rows_rejected, message) "
        f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})"
    )
    if dialect == "sqlite":
        sql = sql.replace("INSERT INTO", "INSERT OR REPLACE INTO")
    cursor.execute(
        sql,
        (run_id, table_name, started_at, finished_at, status, rows_read, rows_loaded, rows_rejected, message),
    )


def connect_mysql(logger: logging.Logger) -> Any:
    try:
        import mysql.connector  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "mysql-connector-python is not installed. Run `pip install -r requirements.txt`."
        ) from exc

    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "3306"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD")
    database = os.getenv("DB_NAME", "ecommerce")

    if not password:
        raise RuntimeError(
            "DB_PASSWORD environment variable is not set. "
            "Copy `.env.example` to `.env` and configure your MySQL credentials."
        )

    logger.info("Connecting to MySQL at %s:%d/%s as '%s'", host, port, database, user)
    return mysql.connector.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
    )


def run_etl_pipeline(
    data_dir: Path,
    conn: Any,
    dialect: str = "mysql",
    batch_size: int = 5000,
    logger: Optional[logging.Logger] = None,
) -> Dict[str, ValidationResult]:
    """Execute the full idempotent ETL pipeline over `data_dir`."""
    log = logger or setup_logging()
    run_id = str(uuid.uuid4())[:12]
    discovered = discover_csv_files(data_dir)

    if not discovered:
        raise FileNotFoundError(
            f"No expected CSV files found in '{data_dir.resolve()}'. "
            "See `data/README.md` for download and placement instructions."
        )

    log.info("Starting ETL run_id=%s | data_dir=%s | discovered=%s", run_id, data_dir, list(discovered.keys()))

    cursor = conn.cursor()
    parent_pks: Dict[str, Set[Any]] = {}
    results: Dict[str, ValidationResult] = {}

    try:
        for spec in TABLE_SPECS:
            if spec.name not in discovered:
                log.info("[%s] CSV not found in %s — skipping", spec.name, data_dir)
                continue

            started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            csv_path = discovered[spec.name]
            log.info("[%s] Reading & validating %s", spec.name, csv_path.name)

            try:
                val_res = validate_and_transform_csv(csv_path, spec, parent_pks, log)
                upsert_sql = build_upsert_sql(spec, dialect)

                for batch in chunked(val_res.valid_rows, batch_size):
                    cursor.executemany(upsert_sql, batch)

                rejected = val_res.rows_read - val_res.rows_valid
                finished_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                log_etl_run(
                    cursor,
                    dialect,
                    run_id,
                    spec.name,
                    started_at,
                    finished_at,
                    "SUCCESS",
                    val_res.rows_read,
                    val_res.rows_valid,
                    rejected,
                    f"Loaded from {csv_path.name}",
                )
                conn.commit()

                parent_pks[spec.name] = val_res.pk_values
                results[spec.name] = val_res
                log.info(
                    "[%s] Loaded %d/%d rows (%d rejected)",
                    spec.name,
                    val_res.rows_valid,
                    val_res.rows_read,
                    rejected,
                )
            except Exception as exc:
                conn.rollback()
                finished_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                log.error("[%s] Failed and rolled back: %s", spec.name, exc)
                try:
                    log_etl_run(
                        cursor,
                        dialect,
                        run_id,
                        spec.name,
                        started_at,
                        finished_at,
                        "FAILED",
                        0,
                        0,
                        0,
                        str(exc)[:500],
                    )
                    conn.commit()
                except Exception:
                    conn.rollback()
                raise
    finally:
        cursor.close()

    print_etl_summary(results, log)
    return results


def print_etl_summary(results: Dict[str, ValidationResult], logger: logging.Logger) -> None:
    logger.info("=== ETL Execution Summary ===")
    for name, r in results.items():
        rejected = r.rows_read - r.rows_valid
        logger.info(
            "  %-12s | read=%-7d | loaded=%-7d | rejected=%-5d (dup=%d, null=%d, type=%d, fk=%d)",
            name,
            r.rows_read,
            r.rows_valid,
            rejected,
            r.rows_duplicate_pk,
            r.rows_missing_required,
            r.rows_invalid_type,
            r.rows_fk_orphan,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Load e-commerce CSVs into MySQL or SQLite.")
    parser.add_argument("--data-dir", default=None, help="Directory containing CSV files.")
    parser.add_argument("--target", choices=("mysql", "sqlite"), default="mysql")
    parser.add_argument("--sqlite-path", default="ecommerce.db", help="SQLite DB path when --target sqlite.")
    parser.add_argument("--batch-size", type=int, default=5000, help="Batch insert size.")
    args = parser.parse_args()

    load_env_file(Path(".env"))
    logger = setup_logging(Path("logs/etl.log"))
    data_dir = Path(args.data_dir or os.getenv("DATA_DIR", "data"))

    if args.target == "sqlite":
        conn = sqlite3.connect(args.sqlite_path)
        conn.execute("PRAGMA foreign_keys = ON;")
    else:
        conn = connect_mysql(logger)

    try:
        run_etl_pipeline(data_dir=data_dir, conn=conn, dialect=args.target, batch_size=args.batch_size, logger=logger)
    finally:
        conn.close()
        logger.info("Database connection closed.")


if __name__ == "__main__":
    main()
