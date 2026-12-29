"""Page 7: Model Performance and Project Information."""

from __future__ import annotations

import json
from pathlib import Path
import streamlit as st


def render() -> None:
    st.header("Model Performance & Platform Architecture")
    st.markdown("""
    - **Dataset:** Brazilian E-Commerce Public Dataset by Olist (`2016-09-04` to `2018-10-17`, `98,207` valid orders, `94,990` unique customers, **R$ 15,739,137.01** total valid revenue). Licensed under **CC BY-NC-SA 4.0** by Olist.
    - **Architecture:** Python ETL $\rightarrow$ MySQL 8.0 Dimensional Warehouse (`fact_orders`, `fact_order_items`, `dim_*`) $\rightarrow$ ML Pipelines (`K-Means`, `Forecasting`, `FP-Growth`) $\rightarrow$ LangGraph Multi-Agent AI + Streamlit & Power BI (`PBIP`).
    """)

    for title, fname in [
        ("Customer Segmentation Metrics", "reports/ml/metrics/customer_segmentation_metrics.json"),
        ("Revenue Forecasting Metrics", "reports/ml/metrics/revenue_forecasting_metrics.json"),
        ("Market Basket Metrics", "reports/ml/metrics/market_basket_metrics.json"),
    ]:
        p = Path(fname)
        if p.exists():
            with st.expander(title):
                st.json(json.loads(p.read_text(encoding="utf-8")))
