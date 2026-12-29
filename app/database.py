"""
app/database.py
---------------
Cached read-only MySQL query helpers for the Streamlit application.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ai.tools import execute_readonly_sql


@st.cache_data(ttl=600, show_spinner=False)
def run_cached_query(sql: str) -> pd.DataFrame:
    """Execute a validated read-only SQL query and cache the DataFrame for 10 minutes."""
    ok, rows, cols, _, _, err = execute_readonly_sql(sql)
    if not ok:
        raise RuntimeError(err or "Query execution failed.")
    return pd.DataFrame(rows, columns=cols)
