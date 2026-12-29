"""
app/components.py
-----------------
Reusable KPI cards, theme CSS, and safe CSV export helpers.
"""

from __future__ import annotations

from typing import List, Tuple
import pandas as pd
import streamlit as st


def inject_theme_css() -> None:
    st.markdown(
        """
        <style>
        .stApp { background-color: #0F172A; color: #FFFFFF; }
        div[data-testid="stMetric"] {
            background-color: #1E293B;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 14px 16px;
        }
        div[data-testid="stMetricValue"] { color: #FFFFFF; }
        div[data-testid="stMetricLabel"] { color: #94A3B8; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(kpis: List[Tuple[str, str]]) -> None:
    cols = st.columns(len(kpis))
    for col, (label, value) in zip(cols, kpis):
        col.metric(label=label, value=value)


def render_safe_csv_download(df: pd.DataFrame, filename: str, label: str = "Download Aggregated CSV") -> None:
    """Allow CSV download ONLY when no raw customer identifier column is present."""
    if df.empty:
        return
    blocked_cols = {"customer_unique_id", "customer_id", "customer_zip_code_prefix"}
    safe_df = df.drop(columns=[c for c in df.columns if c.lower() in blocked_cols], errors="ignore")
    st.download_button(
        label=label,
        data=safe_df.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
    )
