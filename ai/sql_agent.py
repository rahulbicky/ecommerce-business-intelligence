"""
ai/sql_agent.py
---------------
SQL Analytics Agent: translates natural-language questions (including
conversational follow-ups) into read-only MySQL queries via LLM or deterministic
templates, validates via SQLGlot, and executes with bounded retries.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ai.config import MAX_HISTORY_TURNS, SCHEMA_CONTEXT
from ai.llm_provider import LLMClient, LLMProviderError
from ai.state import AgentState
from ai.tools import execute_readonly_sql


def _deterministic_sql_for_question(question: str, history: Optional[List[Dict[str, str]]] = None) -> str:
    q = question.lower()
    hist_text = " ".join(m.get("content", "").lower() for m in (history or [])[-MAX_HISTORY_TURNS:])

    # Follow-up: "Which of these has the highest average order value?"
    if ("which of these" in q or "among these" in q or "from those" in q) and ("average order value" in q or "aov" in q):
        if "category" in hist_text or "categories" in hist_text:
            return """
            WITH top5_cats AS (
                SELECT p.product_category
                FROM fact_order_items foi
                JOIN dim_products p ON foi.product_id = p.product_id
                WHERE foi.is_valid_order = 1
                GROUP BY p.product_category
                ORDER BY SUM(foi.allocated_payment_value) DESC
                LIMIT 5
            )
            SELECT p.product_category,
                   COUNT(DISTINCT foi.order_id) AS total_orders,
                   ROUND(SUM(foi.allocated_payment_value), 2) AS total_revenue,
                   ROUND(SUM(foi.allocated_payment_value) / NULLIF(COUNT(DISTINCT foi.order_id), 0), 2) AS avg_order_value
            FROM fact_order_items foi
            JOIN dim_products p ON foi.product_id = p.product_id
            JOIN top5_cats t ON p.product_category = t.product_category
            WHERE foi.is_valid_order = 1
            GROUP BY p.product_category
            ORDER BY avg_order_value DESC
            """

    if "top" in q and ("category" in q or "categories" in q) or (
        ("category" in q or "categories" in q) and ("highest" in q or "most" in q or "best" in q)
    ):
        limit = 5 if ("5" in q or "five" in q) else 10
        return f"""
        SELECT product_category,
               orders AS total_orders,
               revenue AS total_revenue
        FROM wh_agg_category_summary
        ORDER BY revenue DESC
        LIMIT {limit}
        """

    if "seller" in q:
        return """
        SELECT seller_id,
               seller_state,
               orders AS total_orders,
               revenue AS total_revenue
        FROM wh_agg_seller_summary
        ORDER BY revenue DESC
        LIMIT 10
        """

    if "state" in q or "geographic" in q or "region" in q:
        return """
        SELECT c.customer_state,
               COUNT(DISTINCT fo.order_id) AS total_orders,
               COUNT(DISTINCT fo.customer_unique_id) AS unique_customers,
               ROUND(SUM(fo.total_payment_value), 2) AS total_revenue,
               ROUND(AVG(fo.total_payment_value), 2) AS avg_order_value
        FROM wh_fact_orders fo
        JOIN wh_dim_customers c ON fo.customer_id = c.customer_id
        WHERE fo.is_valid_order = 1
        GROUP BY c.customer_state
        ORDER BY total_revenue DESC
        LIMIT 10
        """

    if "late" in q or "delivery" in q or "on-time" in q:
        return """
        SELECT COUNT(*) AS delivered_orders,
               ROUND(AVG(delivery_days), 2) AS avg_delivery_days,
               SUM(is_late_delivery) AS late_orders,
               ROUND((SUM(is_late_delivery) / NULLIF(COUNT(*), 0)) * 100, 2) AS late_delivery_pct,
               ROUND((1 - (SUM(is_late_delivery) / NULLIF(COUNT(*), 0))) * 100, 2) AS on_time_delivery_pct
        FROM wh_fact_orders
        WHERE is_valid_order = 1 AND delivery_days IS NOT NULL
        """

    if "repeat" in q or "retention" in q:
        import re
        # Check if previous turns mentioned a specific uppercase product category (e.g., HEALTH_BEAUTY)
        cat_match = re.findall(r"\b[A-Z]{2,}_[A-Z0-9_]+\b", " ".join(m.get("content", "") for m in (history or [])[-MAX_HISTORY_TURNS:]))
        if cat_match and ("its" in q or "that" in q or "category" in q or "what about" in q):
            cat_name = cat_match[0].replace("'", "''")
            return f"""
            WITH cat_cust AS (
                SELECT foi.customer_unique_id, COUNT(DISTINCT foi.order_id) AS orders_cnt
                FROM wh_fact_order_items foi
                JOIN wh_dim_products p ON foi.product_id = p.product_id
                WHERE foi.is_valid_order = 1 AND p.product_category = '{cat_name}'
                GROUP BY foi.customer_unique_id
            )
            SELECT '{cat_name}' AS product_category,
                   COUNT(*) AS unique_customers,
                   SUM(CASE WHEN orders_cnt > 1 THEN 1 ELSE 0 END) AS repeat_customers,
                   ROUND((SUM(CASE WHEN orders_cnt > 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)) * 100, 2) AS repeat_purchase_rate_pct
            FROM cat_cust
            """
        return """
        SELECT unique_customers,
               repeat_customers,
               repeat_purchase_rate AS repeat_purchase_rate_pct
        FROM wh_agg_executive_summary
        WHERE summary_id = 1
        """

    if "monthly" in q or "trend" in q:
        return """
        SELECT d.year_month_str,
               COUNT(fo.order_id) AS total_orders,
               ROUND(SUM(fo.total_payment_value), 2) AS total_revenue
        FROM fact_orders fo
        JOIN dim_date d ON fo.order_date_key = d.date_key
        WHERE fo.is_valid_order = 1
        GROUP BY d.year_month_str
        ORDER BY d.year_month_str ASC
        LIMIT 30
        """

    if "payment" in q or "installment" in q:
        return """
        SELECT p.payment_type,
               COUNT(DISTINCT p.order_id) AS orders_count,
               ROUND(SUM(p.payment_value), 2) AS total_payment_value,
               ROUND(AVG(p.payment_installments), 2) AS avg_installments
        FROM payments p
        JOIN fact_orders fo ON p.order_id = fo.order_id
        WHERE fo.is_valid_order = 1
        GROUP BY p.payment_type
        ORDER BY total_payment_value DESC
        """

    if "average order value" in q or "aov" in q:
        return """
        SELECT COUNT(*) AS valid_orders,
               ROUND(SUM(total_payment_value), 2) AS total_revenue,
               ROUND(AVG(total_payment_value), 2) AS avg_order_value
        FROM fact_orders
        WHERE is_valid_order = 1
        """

    # Default executive KPI summary
    return """
    SELECT total_orders AS total_valid_orders,
           unique_customers,
           total_revenue,
           aov AS avg_order_value,
           repeat_purchase_rate AS repeat_purchase_rate_pct,
           on_time_delivery_pct
    FROM wh_agg_executive_summary
    WHERE summary_id = 1
    """


def _strip_sql_fences(sql_text: str) -> str:
    txt = sql_text.strip()
    if txt.startswith("```"):
        lines = txt.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        txt = "\n".join(lines).strip()
    return txt


def _has_custom_filters_or_complexity(question: str, history: Optional[List[Dict[str, str]]] = None) -> bool:
    """Return True if the question includes dates, states, comparisons, or follow-up context."""
    import re
    q = question.lower()
    if re.search(r"\b201[6-8]\b|\d{4}-\d{2}", q):
        return True
    if re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\b", q):
        return True
    if re.search(r"\b(sp|rj|mg|rs|pr|sc|ba|df|es|go|pe|ce|pa|mt|ma|ms|pb|pi|rn|al|se|to|ro|am|ac|ap|rr)\b", q):
        return True
    if any(tok in q for tok in ("between", "greater than", "less than", "more than", "under ", "over ", "bottom", "compare", "vs ")):
        return True
    if history and any(m in q for m in ("what about", "how about", "its ", "their ", "which of these", "among these", "from those", "that category")):
        return True
    return False


def _match_confident_template(question: str) -> Optional[str]:
    """Return fast wh_agg_*/wh_* SQL only for confident, unfiltered standard intents."""
    q = question.lower()
    if "top" in q and ("category" in q or "categories" in q) or (
        ("category" in q or "categories" in q) and ("highest" in q or "most" in q or "best" in q)
    ):
        return _deterministic_sql_for_question(question)
    if any(k in q for k in ("total revenue", "historical revenue", "total sales", "average order value", "aov", "seller", "state", "geographic", "late", "delivery", "on-time", "repeat", "retention", "monthly", "trend", "payment", "installment")):
        return _deterministic_sql_for_question(question)
    return None


def run_sql_agent(state: AgentState, llm: Optional[LLMClient] = None, conn: Optional[Any] = None) -> Dict[str, Any]:
    question = state.get("question", "")
    history = state.get("history") or []
    steps = list(state.get("workflow_steps") or [])
    retries = int(state.get("retry_count") or 0)
    prev_error = state.get("sql_error")
    llm_calls = int(state.get("llm_calls") or 0)
    client = llm or LLMClient()

    raw_sql: Optional[str] = None
    if not prev_error and not _has_custom_filters_or_complexity(question, history):
        raw_sql = _match_confident_template(question)

    if raw_sql is None and client.is_live_llm():
        hist_str = "\n".join(f"{m['role']}: {m['content']}" for m in history[-MAX_HISTORY_TURNS:])
        sys_prompt = (
            "You are a senior MySQL analytics engineer. Generate ONLY a single valid read-only MySQL SELECT (or WITH CTE) query. "
            "Never use INSERT/UPDATE/DELETE/DROP or system schemas. Prefer `wh_agg_*` and `wh_*` tables. "
            "Return ONLY the SQL query without markdown fences or explanation.\n\n" + SCHEMA_CONTEXT
        )
        usr_prompt = f"Conversation history:\n{hist_str}\n\nQuestion: {question}"
        if prev_error:
            usr_prompt += f"\n\nPrevious SQL failed with error: {prev_error}. Fix the SQL."
        try:
            raw_sql = _strip_sql_fences(client.invoke(sys_prompt, usr_prompt))
            llm_calls += 1
        except LLMProviderError:
            raw_sql = None

    if not raw_sql:
        raw_sql = _deterministic_sql_for_question(question, history)

    ok, rows, cols, tables_used, validated_sql, err = execute_readonly_sql(raw_sql, conn=conn)
    if not ok:
        if client.is_live_llm() and retries == 0:
            fallback_sql = _deterministic_sql_for_question(question, history)
            ok2, rows2, cols2, tables2, val_sql2, err2 = execute_readonly_sql(fallback_sql, conn=conn)
            if ok2:
                steps.append(f"SQL Analytics Agent: executed fallback read-only SQL ({len(rows2)} rows)")
                return {
                    "sql_query": val_sql2,
                    "sql_result": rows2,
                    "sql_columns": cols2,
                    "sql_error": None,
                    "data_sources": list(set((state.get("data_sources") or []) + tables2)),
                    "workflow_steps": steps,
                    "llm_mode": client.mode,
                    "llm_calls": llm_calls,
                }
        steps.append(f"SQL Analytics Agent: error ({err})")
        return {
            "sql_query": validated_sql or raw_sql,
            "sql_result": [],
            "sql_columns": [],
            "sql_error": err,
            "retry_count": retries + 1,
            "workflow_steps": steps,
            "llm_mode": client.mode,
            "llm_calls": llm_calls,
        }

    steps.append(f"SQL Analytics Agent: executed read-only SQL ({len(rows)} rows from {tables_used})")
    return {
        "sql_query": validated_sql,
        "sql_result": rows,
        "sql_columns": cols,
        "sql_error": None,
        "data_sources": list(set((state.get("data_sources") or []) + tables_used)),
        "workflow_steps": steps,
        "llm_mode": client.mode,
        "llm_calls": llm_calls,
    }
