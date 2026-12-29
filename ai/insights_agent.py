"""
ai/insights_agent.py
--------------------
Business Insights Agent: interprets SQL and ML outputs into observed facts
and actionable business recommendations.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from ai.llm_provider import LLMClient, LLMProviderError
from ai.state import AgentState


def _deterministic_insights(state: AgentState) -> str:
    parts = []
    sql_rows = state.get("sql_result") or []
    ml_data = state.get("ml_result") or {}

    if sql_rows:
        parts.append(f"**Observed SQL Results ({len(sql_rows)} rows):** Top record: `{sql_rows[0]}`.")
        if len(sql_rows) > 1:
            parts.append(f"Total rows returned: `{len(sql_rows)}` (ordered by query ranking).")

    if "segmentation" in ml_data and isinstance(ml_data["segmentation"], list):
        segs = ml_data["segmentation"]
        summary_str = "; ".join(
            f"{s['segment_label']}: {int(s['customer_count']):,} customers ({s['customer_share_pct']}%, avg spend R$ {float(s['avg_monetary']):,.2f})"
            for s in segs
        )
        parts.append(f"**ML Customer Segments (K=3, Silhouette 0.4021):** {summary_str}.")

    if "forecast_30d" in ml_data and isinstance(ml_data["forecast_30d"], list) and ml_data["forecast_30d"]:
        fc_rows = ml_data["forecast_30d"]
        total_30d = sum(float(r["predicted_revenue"]) for r in fc_rows)
        model_name = fc_rows[0].get("model_name", "MovingAverage_7D")
        parts.append(
            f"**Historical Revenue Forecast (30 days post-2018-08-31 via `{model_name}`):** "
            f"Projected 30-day total is **R$ {total_30d:,.2f}** (note: based on historical 2017–2018 Olist data, not current live sales)."
        )

    if "association_rules" in ml_data and isinstance(ml_data["association_rules"], list) and ml_data["association_rules"]:
        top_rule = ml_data["association_rules"][0]
        parts.append(
            f"**Market Basket Cross-Sell:** Strongest rule `{top_rule['antecedents']} -> {top_rule['consequents']}` "
            f"({top_rule['level']} level, Support={top_rule['support']}, Confidence={top_rule['confidence']}, Lift={top_rule['lift']}). "
            "Note: Olist has only 0.80% multi-category orders, so popularity fallback covers sparse items."
        )

    if not parts:
        return "No query or ML records were returned for this request."
    return "\n\n".join(parts)


def run_insights_agent(state: AgentState, llm: Optional[LLMClient] = None) -> Dict[str, Any]:
    steps = list(state.get("workflow_steps") or [])
    client = llm or LLMClient()

    if state.get("sql_error"):
        steps.append("Business Insights Agent: skipped due to SQL error")
        return {"insights": f"Unable to generate insights: {state['sql_error']}", "workflow_steps": steps}

    insights_text: Optional[str] = None
    if client.is_live_llm():
        payload = {
            "question": state.get("question"),
            "sql_result_sample": (state.get("sql_result") or [])[:15],
            "ml_result": state.get("ml_result"),
        }
        sys_prompt = (
            "You are a senior e-commerce business analyst. Summarize ONLY the exact numbers present in the provided JSON. "
            "Separate Observed Facts from Inferred Recommendations. Never invent numbers."
        )
        try:
            insights_text = client.invoke(sys_prompt, json.dumps(payload, default=str)[:6000])
        except LLMProviderError:
            insights_text = None

    if not insights_text:
        insights_text = _deterministic_insights(state)

    steps.append(f"Business Insights Agent: synthesized insights (mode={client.mode})")
    return {"insights": insights_text, "llm_mode": client.mode, "workflow_steps": steps}
