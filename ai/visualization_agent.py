"""
ai/visualization_agent.py
-------------------------
Visualization Agent: selects an appropriate Plotly chart specification
based on the retrieved SQL or ML result shape.
"""

from __future__ import annotations

from typing import Any, Dict

from ai.state import AgentState


def run_visualization_agent(state: AgentState) -> Dict[str, Any]:
    steps = list(state.get("workflow_steps") or [])
    sql_rows = state.get("sql_result") or []
    ml_data = state.get("ml_result") or {}
    chart_spec: Dict[str, Any] | None = None

    if len(sql_rows) >= 2:
        cols = list(sql_rows[0].keys())
        num_cols = [c for c in cols if isinstance(sql_rows[0][c], (int, float))]
        cat_cols = [c for c in cols if c not in num_cols]
        if cat_cols and num_cols:
            x_col = cat_cols[0]
            y_col = num_cols[-1]
            chart_type = "line" if ("month" in x_col.lower() or "date" in x_col.lower()) else "bar"
            if "payment_type" in x_col.lower() and len(sql_rows) <= 6:
                chart_type = "pie"
            chart_spec = {
                "chart_type": chart_type,
                "data": sql_rows,
                "x": x_col,
                "y": y_col,
                "title": f"{y_col.replace('_', ' ').title()} by {x_col.replace('_', ' ').title()}",
            }
    elif "segmentation" in ml_data and isinstance(ml_data["segmentation"], list) and ml_data["segmentation"]:
        chart_spec = {
            "chart_type": "bar",
            "data": ml_data["segmentation"],
            "x": "segment_label",
            "y": "customer_count",
            "title": "ML Customer Segments (Unique Customers)",
        }
    elif "forecast_30d" in ml_data and isinstance(ml_data["forecast_30d"], list) and ml_data["forecast_30d"]:
        chart_spec = {
            "chart_type": "line",
            "data": ml_data["forecast_30d"],
            "x": "forecast_date",
            "y": "predicted_revenue",
            "title": "30-Day Historical Continuation Revenue Forecast (Post-2018-08-31)",
        }
    elif "association_rules" in ml_data and isinstance(ml_data["association_rules"], list) and ml_data["association_rules"]:
        chart_spec = {
            "chart_type": "bar",
            "data": ml_data["association_rules"][:10],
            "x": "antecedents",
            "y": "lift",
            "title": "Top Association Rules by Lift",
        }

    steps.append(f"Visualization Agent: selected {chart_spec['chart_type'] if chart_spec else 'table/kpi'}")
    return {"chart_spec": chart_spec, "workflow_steps": steps}
