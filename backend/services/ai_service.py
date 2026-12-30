"""
backend/services/ai_service.py
------------------------------
Wraps the existing LangGraph multi-agent Text-to-SQL assistant (ai/graph.py)
with bounded TTL caching for eligible single-turn analytical queries,
warehouse freshness-aware cache keys, and accurate mode/latency reporting.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List

from ai.graph import ask_analytics_assistant
from ai.llm_provider import LLMClient
from backend.core.cache import build_cache_key, _cache, _lock
from backend.core.database import execute_query
from backend.schemas.analytics import AIQueryRequest

_NON_CACHEABLE_INTENTS = frozenset({"blocked", "greeting", "ambiguous", "out_of_scope"})


def _get_warehouse_freshness() -> str:
    try:
        rows = execute_query("SELECT MAX(refreshed_at) AS max_refreshed FROM wh_refresh_metadata")
        if rows and rows[0].get("max_refreshed"):
            return str(rows[0]["max_refreshed"])
    except Exception:
        pass
    return "unknown"


def run_ai_query(payload: AIQueryRequest) -> Dict[str, Any]:
    """Execute the LangGraph assistant with selective single-turn TTL caching."""
    t0 = time.perf_counter()
    client = LLMClient()
    history = [{"role": t.role, "content": t.content} for t in payload.history]
    eligible_for_cache = len(history) == 0

    cache_key = None
    if eligible_for_cache:
        freshness = _get_warehouse_freshness()
        cache_key = build_cache_key(
            "ai_query",
            question=payload.question.strip().lower(),
            provider=client.mode,
            model=client.groq_model,
            freshness=freshness,
        )
        with _lock:
            cached = _cache.get(cache_key)
        if cached is not None:
            resp = dict(cached)
            resp["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            resp["llm_calls"] = 0
            return resp

    result = ask_analytics_assistant(payload.question, history=history, llm=client)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    intent = str(result.get("intent", result.get("domain", "unknown")))
    effective_mode = str(result.get("llm_mode", client.mode))
    verified = bool(result.get("verified", False))

    limitations: List[str] = []
    if effective_mode == "deterministic":
        limitations.append(
            "Running in 'deterministic' mode (live cloud LLM not used for synthesis)."
        )
    if result.get("verification_notes"):
        limitations.extend(str(n) for n in result["verification_notes"])

    response_payload: Dict[str, Any] = {
        "question": payload.question,
        "intent": intent,
        "llm_mode": effective_mode,
        "answer": str(result.get("answer", "")),
        "sql_query": result.get("sql_query"),
        "sql_result": result.get("sql_result") or [],
        "chart_spec": result.get("chart_spec"),
        "verified": verified,
        "verification_notes": [str(n) for n in (result.get("verification_notes") or [])],
        "workflow_steps": [str(s) for s in (result.get("workflow_steps") or [])],
        "limitations": limitations,
        "latency_ms": latency_ms,
        "llm_calls": int(result.get("llm_calls") or 0),
    }

    if (
        eligible_for_cache
        and cache_key is not None
        and verified
        and intent not in _NON_CACHEABLE_INTENTS
        and not result.get("sql_error")
    ):
        with _lock:
            _cache[cache_key] = dict(response_payload)

    return response_payload
