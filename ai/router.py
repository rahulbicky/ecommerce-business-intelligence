"""
ai/router.py
------------
Query Router node: enforces prompt-injection guardrails, resolves follow-up
context from session history, and routes to SQL, ML, or Hybrid workflows.
"""

from __future__ import annotations

from typing import Any, Dict

from ai.sql_validator import detect_prompt_injection
from ai.state import AgentState


def route_query(state: AgentState) -> Dict[str, Any]:
    question = (state.get("question") or "").strip()
    steps = list(state.get("workflow_steps") or [])

    injection_reason = detect_prompt_injection(question)
    if injection_reason:
        steps.append(f"Query Router: BLOCKED ({injection_reason})")
        return {
            "domain": "blocked",
            "needs_sql": False,
            "needs_ml": False,
            "verified": False,
            "verification_notes": [injection_reason],
            "answer": injection_reason,
            "workflow_steps": steps,
        }

    q = question.lower()
    ml_keywords = (
        "forecast", "predict", "30 day", "90 day", "30-day", "90-day",
        "cluster", "k-means", "kmeans", "ml segment", "compare customer segment",
        "at risk", "at-risk", "recommend", "frequently purchased", "basket",
        "association rule", "lift", "confidence", "silhouette",
    )
    sql_keywords = (
        "revenue", "sales", "order", "aov", "average order", "category", "categories",
        "seller", "state", "city", "delivery", "late", "payment", "installment",
        "repeat purchase", "retention", "cohort", "month", "trend", "highest", "top",
    )

    wants_ml = any(k in q for k in ml_keywords)
    wants_sql = any(k in q for k in sql_keywords)

    # Determine ML topic if ML is involved
    ml_topic = "all"
    if any(k in q for k in ("forecast", "predict", "30 day", "90 day", "30-day", "90-day")):
        ml_topic = "forecast"
    elif any(k in q for k in ("recommend", "frequently purchased", "basket", "association", "lift")):
        ml_topic = "recommendations"
    elif any(k in q for k in ("cluster", "k-means", "kmeans", "segment", "at risk", "at-risk")):
        ml_topic = "segmentation"

    if wants_ml and wants_sql and not any(k in q for k in ("forecast", "recommend", "frequently purchased")):
        domain = "hybrid"
        needs_sql, needs_ml = True, True
    elif wants_ml:
        domain = "ml"
        needs_sql, needs_ml = False, True
    else:
        domain = "sql"
        needs_sql, needs_ml = True, False

    steps.append(f"Query Router: domain={domain} (sql={needs_sql}, ml={needs_ml}, ml_topic={ml_topic})")
    return {
        "domain": domain,
        "needs_sql": needs_sql,
        "needs_ml": needs_ml,
        "ml_topic": ml_topic,
        "retry_count": 0,
        "workflow_steps": steps,
    }
