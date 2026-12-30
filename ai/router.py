"""
ai/router.py
------------
Query Router node: enforces prompt-injection / destructive-SQL guardrails,
classifies conversational vs analytical intents (greeting, ambiguous, out_of_scope,
follow-up, sql, ml, hybrid), and avoids unnecessary SQL/LLM calls.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from ai.config import MAX_HISTORY_TURNS
from ai.sql_validator import detect_prompt_injection
from ai.state import AgentState

_GREETING_RE = re.compile(
    r"^(hi+|hii+|hello+|helo+|hey+|heyy+|yo|sup|good\s*(morning|afternoon|evening|night)|"
    r"greetings|howdy|namaste|namaskar|pranam|salaam|"
    r"how\s+(are|r)\s+(you|u)(\s+doing)?|kaise\s+ho|kya\s+haal(\s+hai)?|sab\s+badhiya|"
    r"who\s+(are|r)\s+(you|u)|aap\s+kaun\s+ho|what\s+can\s+(you|u)\s+do|kya\s+kar\s+sakte\s+ho|"
    r"thanks|thank\s*you|thx|shukriya|dhanyawad|bye|goodbye|alvida|"
    r"nice|great|awesome|cool|theek\s+hai|achha)[!?. ]*$",
    re.IGNORECASE,
)

_AMBIGUOUS_RE = re.compile(
    r"^(i\s+have\s+a\s+question|ek\s+sawal\s+hai|mujhe\s+ek\s+question\s+hai|"
    r"can\s+you\s+help(\s+me)?|help(\s+me)?|madad\s+chahiye|question|"
    r"tell\s+me\s+more|analyze|show\s+me|check\s+this|ok|okay)[!?. ]*$",
    re.IGNORECASE,
)

_OUT_OF_SCOPE_KEYWORDS = (
    "weather", "recipe", "cook", "football", "cricket", "movie", "song",
    "stock price", "bitcoin", "crypto", "president", "capital of", "translate",
    "write a poem", "joke", "homework",
)

_FOLLOWUP_MARKERS = (
    "what about", "how about", "its ", "their ", "that category", "those ",
    "which of these", "among these", "from those", "same for",
)


def route_query(state: AgentState) -> Dict[str, Any]:
    question = (state.get("question") or "").strip()
    history = (state.get("history") or [])[-MAX_HISTORY_TURNS:]
    steps = list(state.get("workflow_steps") or [])

    injection_reason = detect_prompt_injection(question)
    if injection_reason:
        steps.append(f"Query Router: BLOCKED ({injection_reason})")
        return {
            "domain": "blocked",
            "intent": "blocked",
            "needs_sql": False,
            "needs_ml": False,
            "verified": False,
            "verification_notes": [injection_reason],
            "answer": injection_reason,
            "workflow_steps": steps,
        }

    q = question.lower()

    if _GREETING_RE.match(q):
        steps.append("Query Router: domain=greeting (no SQL/LLM required)")
        return {
            "domain": "greeting",
            "intent": "greeting",
            "needs_sql": False,
            "needs_ml": False,
            "verified": True,
            "verification_notes": [],
            "workflow_steps": steps,
        }

    if _AMBIGUOUS_RE.match(q):
        steps.append("Query Router: domain=ambiguous (clarification requested)")
        return {
            "domain": "ambiguous",
            "intent": "ambiguous",
            "needs_sql": False,
            "needs_ml": False,
            "verified": True,
            "verification_notes": [],
            "workflow_steps": steps,
        }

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
        "customer", "olist", "freight", "improve", "kpi", "total",
    )

    wants_ml = any(k in q for k in ml_keywords)
    wants_sql = any(k in q for k in sql_keywords)
    is_followup = bool(history) and any(m in q for m in _FOLLOWUP_MARKERS)

    if any(k in q for k in _OUT_OF_SCOPE_KEYWORDS) and not (wants_ml or wants_sql):
        steps.append("Query Router: domain=out_of_scope (no SQL required)")
        return {
            "domain": "out_of_scope",
            "intent": "out_of_scope",
            "needs_sql": False,
            "needs_ml": False,
            "verified": True,
            "verification_notes": [],
            "workflow_steps": steps,
        }

    # If a short question has no analytics/ML keywords and isn't a contextual follow-up, ask for clarification
    if not (wants_ml or wants_sql or is_followup):
        steps.append("Query Router: domain=ambiguous (no analytics keywords)")
        return {
            "domain": "ambiguous",
            "intent": "ambiguous",
            "needs_sql": False,
            "needs_ml": False,
            "verified": True,
            "verification_notes": [],
            "workflow_steps": steps,
        }

    # Determine ML topic if ML is involved
    ml_topic = "all"
    if any(k in q for k in ("forecast", "predict", "30 day", "90 day", "30-day", "90-day")):
        ml_topic = "forecast"
    elif any(k in q for k in ("recommend", "frequently purchased", "basket", "association", "lift")):
        ml_topic = "recommendations"
    elif any(k in q for k in ("cluster", "k-means", "kmeans", "segment", "at risk", "at-risk")):
        ml_topic = "segmentation"
    elif "improve" in q and ("repeat" in q or "retention" in q):
        # Strategy question: combine SQL repeat-purchase metrics + ML segmentation recommendations
        wants_sql = True
        wants_ml = True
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

    intent = "follow_up" if is_followup else domain
    steps.append(f"Query Router: domain={domain} intent={intent} (sql={needs_sql}, ml={needs_ml}, ml_topic={ml_topic})")
    return {
        "domain": domain,
        "intent": intent,
        "needs_sql": needs_sql,
        "needs_ml": needs_ml,
        "ml_topic": ml_topic,
        "retry_count": 0,
        "workflow_steps": steps,
    }
