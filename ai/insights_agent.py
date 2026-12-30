"""
ai/insights_agent.py
--------------------
Business Insights Agent: converts SQL and ML outputs into clear,
human-readable Markdown explanations and actionable recommendations.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from ai.llm_provider import LLMClient, LLMProviderError
from ai.state import AgentState


def _format_value(key: str, val: Any) -> str:
    if val is None:
        return "N/A"
    if isinstance(val, (int, float)):
        k = key.lower()
        if any(tok in k for tok in ("revenue", "value", "aov", "spend", "monetary", "freight")):
            return f"R$ {float(val):,.2f}"
        if any(tok in k for tok in ("pct", "rate", "share")):
            return f"{float(val):.2f}%"
        if isinstance(val, int) or float(val).is_integer():
            return f"{int(val):,}"
        return f"{float(val):,.2f}"
    return str(val)


def _format_sql_markdown(sql_rows: List[Dict[str, Any]]) -> str:
    if len(sql_rows) == 1:
        bullets = [
            f"- **{k.replace('_', ' ').title()}:** {_format_value(k, v)}"
            for k, v in sql_rows[0].items()
        ]
        return "### Key Findings\n" + "\n".join(bullets)

    top_rows = sql_rows[:5]
    cols = list(top_rows[0].keys())
    header = "| " + " | ".join(c.replace("_", " ").title() for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = [
        "| " + " | ".join(_format_value(c, r.get(c)) for c in cols) + " |"
        for r in top_rows
    ]
    return (
        f"### Top Results ({len(sql_rows)} rows returned)\n\n"
        + "\n".join([header, sep, *body])
    )


def _deterministic_insights(state: AgentState) -> str:
    parts: List[str] = []
    sql_rows = state.get("sql_result") or []
    ml_data = state.get("ml_result") or {}
    q = (state.get("question") or "").lower()

    if sql_rows:
        parts.append(_format_sql_markdown(sql_rows))

    if "segmentation" in ml_data and isinstance(ml_data["segmentation"], list):
        segs = ml_data["segmentation"]
        lines = [
            f"- **{s['segment_label']}:** {int(s['customer_count']):,} customers "
            f"({s['customer_share_pct']}%, avg spend R$ {float(s['avg_monetary']):,.2f}) — {s['recommendation']}"
            for s in segs
        ]
        parts.append("### Customer Segmentation Insights (K-Means, Silhouette 0.4021)\n" + "\n".join(lines))

    if "forecast_30d" in ml_data and isinstance(ml_data["forecast_30d"], list) and ml_data["forecast_30d"]:
        fc_rows = ml_data["forecast_30d"]
        total_30d = sum(float(r["predicted_revenue"]) for r in fc_rows)
        model_name = fc_rows[0].get("model_name", "MovingAverage_7D")
        parts.append(
            f"### 30-Day Revenue Forecast (`{model_name}`)\n"
            f"- Projected 30-day revenue post-2018-08-31: **R$ {total_30d:,.2f}**.\n"
            "- *Note:* Projections continue historical 2017–2018 Olist trends and do not represent live sales."
        )

    if "association_rules" in ml_data and isinstance(ml_data["association_rules"], list) and ml_data["association_rules"]:
        top_rule = ml_data["association_rules"][0]
        parts.append(
            "### Market Basket Cross-Sell Insights\n"
            f"- Strongest association rule: `{top_rule['antecedents']}` → `{top_rule['consequents']}` "
            f"({top_rule['level']} level, Confidence: {top_rule['confidence']}, Lift: {top_rule['lift']}).\n"
            "- Because only 0.80% of Olist orders span multiple categories, popularity-based fallback covers sparse items."
        )

    if "improve" in q or "recommend" in q or "repeat" in q or "retention" in q:
        parts.append(
            "### Actionable Recommendations\n"
            "- Launch targeted post-purchase win-back campaigns for the **At-Risk** segment within 30–60 days of first order.\n"
            "- Incentivize second orders with category-relevant bundles or free-shipping thresholds to lift the 3.04% repeat rate."
        )

    if not parts:
        return "No matching database or ML records were found for your question."
    return "\n\n".join(parts)


def run_insights_agent(state: AgentState, llm: Optional[LLMClient] = None) -> Dict[str, Any]:
    steps = list(state.get("workflow_steps") or [])
    client = llm or LLMClient()

    if state.get("sql_error"):
        steps.append("Business Insights Agent: skipped due to SQL error")
        return {"insights": f"Unable to generate insights: {state['sql_error']}", "workflow_steps": steps}

    insights_text: Optional[str] = None
    effective_mode = "deterministic"
    llm_calls = int(state.get("llm_calls") or 0)
    if client.is_live_llm():
        payload = {
            "question": state.get("question"),
            "history": (state.get("history") or [])[-4:],
            "sql_result_sample": (state.get("sql_result") or [])[:15],
            "ml_result": state.get("ml_result"),
        }
        sys_prompt = (
            "You are a senior e-commerce business analyst. Convert the provided JSON query/ML results into a clear, "
            "concise, human-readable English Markdown response with:\n"
            "1. A brief direct answer to the user's question.\n"
            "2. Bullet points or a compact Markdown table for key metrics (formatted in Brazilian Real R$ using standard international punctuation: commas for thousands and periods for decimals, e.g., R$ 15,739,137.01 and 3.04%).\n"
            "3. Actionable business recommendations grounded strictly in the observed data.\n"
            "CRITICAL: Always respond in English. Never use spaces as thousand separators or commas as decimal points. Never print raw Python dicts or raw JSON. Never invent numbers not present in the JSON."
        )
        try:
            insights_text = client.invoke(sys_prompt, json.dumps(payload, default=str)[:6000])
            effective_mode = client.mode
            llm_calls += 1
        except LLMProviderError:
            insights_text = None

    if not insights_text:
        insights_text = _deterministic_insights(state)

    steps.append(f"Business Insights Agent: synthesized insights (mode={effective_mode})")
    return {"insights": insights_text, "llm_mode": effective_mode, "llm_calls": llm_calls, "workflow_steps": steps}
