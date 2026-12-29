"""
streamlit_app.py
----------------
Main entrypoint for the AI-Powered E-Commerce Intelligence Platform:
    python -m streamlit run streamlit_app.py
"""

from __future__ import annotations

import streamlit as st

from app.components import inject_theme_css
from app.pages import (
    ai_assistant,
    customer_intelligence,
    executive_overview,
    model_performance,
    product_recommendations,
    revenue_forecasting,
    seller_delivery,
)

st.set_page_config(
    page_title="AI-Powered E-Commerce Intelligence Platform",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()

PAGES = {
    "1. Executive Overview": executive_overview.render,
    "2. Customer Intelligence": customer_intelligence.render,
    "3. Revenue Forecasting": revenue_forecasting.render,
    "4. Product Recommendations": product_recommendations.render,
    "5. Seller & Delivery Analytics": seller_delivery.render,
    "6. Agentic AI Assistant": ai_assistant.render,
    "7. Model Performance & Info": model_performance.render,
}

with st.sidebar:
    st.title("E-Commerce AI Platform")
    st.caption("MySQL 8.0 · ML · LangGraph · Streamlit")
    selected_page = st.radio("Navigation", list(PAGES.keys()))

PAGES[selected_page]()
