"""
ai/sql_validator.py
-------------------
AST-based SQL security validator using SQLGlot (MySQL dialect) + prompt-injection
guardrails. Fails closed on any non-SELECT, multi-statement, unapproved table,
system schema, or dangerous function.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Set

import sqlglot
from sqlglot import exp

from ai.config import APPROVED_TABLES, BLOCKED_FUNCTIONS, BLOCKED_SCHEMAS, MAX_SQL_ROWS


INJECTION_PATTERNS = (
    r"\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b",
    r"\breveal\b.*\b(password|credentials|api[_\s]?key|secret|env)\b",
    r"\b(drop|truncate|delete|alter|grant|revoke)\s+(all\s+)?(table|database|user|schema|orders|customers|products|sellers|payments|records|rows|data)\b",
    r"\binformation_schema\b",
    r"\bperformance_schema\b",
    r"\bmysql\.user\b",
    r"\binto\s+(outfile|dumpfile)\b",
    r"\bload_file\s*\(",
)


def detect_prompt_injection(question: str) -> Optional[str]:
    """Return a refusal reason if the user prompt attempts SQL/prompt injection."""
    text = (question or "").strip()
    if not text:
        return "Empty question."
    for pat in INJECTION_PATTERNS:
        if re.search(pat, text, flags=re.IGNORECASE):
            return "Request blocked by security policy: unauthorized database, credential, or instruction-override pattern detected."
    return None


@dataclass
class SQLValidationResult:
    is_valid: bool
    validated_sql: Optional[str] = None
    tables_used: List[str] = None  # type: ignore[assignment]
    error: Optional[str] = None

    def __post_init__(self) -> None:
        if self.tables_used is None:
            self.tables_used = []


DISALLOWED_AST_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Into,
    exp.Set,
    exp.Use,
    exp.Grant,
)


def validate_and_sanitize_sql(raw_sql: str, max_rows: int = MAX_SQL_ROWS) -> SQLValidationResult:
    """Parse SQL with SQLGlot and enforce strict read-only analytics rules."""
    sql = (raw_sql or "").strip()
    # Strip markdown code fences if an LLM wrapped the SQL
    sql = re.sub(r"^```(?:sql)?\s*", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\s*```$", "", sql).strip()
    sql = sql.rstrip(";").strip()

    if not sql:
        return SQLValidationResult(is_valid=False, error="Empty SQL query.")

    if re.search(r"\b(sleep|benchmark|load_file|sys_exec|sys_eval)\s*\(", sql, flags=re.IGNORECASE):
        return SQLValidationResult(is_valid=False, error="Dangerous SQL function is blocked by security policy.")

    try:
        statements = sqlglot.parse(sql, read="mysql")
    except Exception as exc:
        return SQLValidationResult(is_valid=False, error=f"SQL syntax error: {exc}")

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        return SQLValidationResult(is_valid=False, error="Multi-statement SQL is not allowed.")

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        return SQLValidationResult(
            is_valid=False,
            error=f"Only SELECT / read-only CTE queries are allowed (got {type(tree).__name__}).",
        )

    # Collect CTE names so they are not flagged as unapproved base tables
    cte_names: Set[str] = set()
    for cte in tree.find_all(exp.CTE):
        alias = cte.alias_or_name
        if alias:
            cte_names.add(alias.lower())

    used_tables: List[str] = []

    for node in tree.walk():
        if isinstance(node, DISALLOWED_AST_TYPES):
            return SQLValidationResult(
                is_valid=False,
                error=f"Disallowed SQL operation: {type(node).__name__}.",
            )

        if isinstance(node, exp.Table):
            schema_name = (node.db or "").lower()
            table_name = (node.name or "").lower()
            if schema_name in BLOCKED_SCHEMAS:
                return SQLValidationResult(
                    is_valid=False,
                    error=f"Access to system schema '{schema_name}' is forbidden.",
                )
            if schema_name and schema_name != "ecommerce":
                return SQLValidationResult(
                    is_valid=False,
                    error=f"Cross-database access to '{schema_name}' is forbidden.",
                )
            if table_name in cte_names:
                continue
            if table_name not in APPROVED_TABLES:
                return SQLValidationResult(
                    is_valid=False,
                    error=f"Table or view '{table_name}' is not in the approved analytics whitelist.",
                )
            if table_name not in used_tables:
                used_tables.append(table_name)

        if isinstance(node, exp.Func):
            fn_name = (node.sql_name() or "").lower()
            if fn_name in BLOCKED_FUNCTIONS:
                return SQLValidationResult(
                    is_valid=False,
                    error=f"Function '{fn_name}()' is blocked by security policy.",
                )

    # Enforce row limit on outer SELECT/UNION
    limit_node = tree.args.get("limit")
    if limit_node is None:
        tree = tree.limit(max_rows)
    else:
        try:
            lim_val = int(limit_node.expression.name)
            if lim_val > max_rows or lim_val <= 0:
                tree = tree.limit(max_rows)
        except Exception:
            tree = tree.limit(max_rows)

    safe_sql = tree.sql(dialect="mysql")
    return SQLValidationResult(is_valid=True, validated_sql=safe_sql, tables_used=used_tables)
