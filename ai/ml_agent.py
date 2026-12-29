"""
ai/ml_agent.py
--------------
Machine Learning Agent: retrieves precomputed ML segmentation, forecasting,
and market-basket recommendation results from MySQL ML tables.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from ai.state import AgentState
from ai.tools import fetch_ml_results


def run_ml_agent(state: AgentState, conn: Optional[Any] = None) -> Dict[str, Any]:
    topic = state.get("ml_topic") or "all"
    steps = list(state.get("workflow_steps") or [])
    sources = list(state.get("data_sources") or [])

    ml_data = fetch_ml_results(topic=topic, conn=conn)
    table_map = {
        "segmentation": ["ml_customer_segment_summary"],
        "forecast_metrics": ["ml_forecast_metrics"],
        "forecast_30d": ["ml_revenue_forecasts"],
        "category_forecasts": ["ml_category_forecasts"],
        "association_rules": ["ml_association_rules"],
        "recommendations": ["ml_product_recommendations"],
    }
    for k in ml_data:
        sources.extend(table_map.get(k, []))

    steps.append(f"ML Agent: retrieved precomputed '{topic}' tables from MySQL")
    return {
        "ml_result": ml_data,
        "data_sources": sorted(set(sources)),
        "workflow_steps": steps,
    }
