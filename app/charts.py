"""
app/charts.py
-------------
Reusable dark-navy + orange Plotly visualizations for Streamlit pages.
"""

from __future__ import annotations

from typing import Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

DARK_BG = "#0F172A"
CARD_BG = "#1E293B"
ACCENT = "#FF7900"
PALETTE = ["#FF7900", "#38BDF8", "#22C55E", "#A855F7", "#FACC15", "#EF4444"]


def _style_fig(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=title,
        paper_bgcolor=CARD_BG,
        plot_bgcolor=CARD_BG,
        font=dict(color="#FFFFFF", family="Segoe UI"),
        margin=dict(l=24, r=24, t=48, b=24),
        xaxis=dict(gridcolor="#334155"),
        yaxis=dict(gridcolor="#334155"),
    )
    return fig


def plot_bar(df: pd.DataFrame, x: str, y: str, title: str, orientation: str = "v") -> go.Figure:
    fig = px.bar(df, x=x, y=y, orientation=orientation, color_discrete_sequence=[ACCENT])
    return _style_fig(fig, title)


def plot_line(df: pd.DataFrame, x: str, y: str, title: str) -> go.Figure:
    fig = px.line(df, x=x, y=y, markers=True, color_discrete_sequence=[ACCENT])
    return _style_fig(fig, title)


def plot_pie(df: pd.DataFrame, names: str, values: str, title: str) -> go.Figure:
    fig = px.pie(df, names=names, values=values, hole=0.45, color_discrete_sequence=PALETTE)
    return _style_fig(fig, title)


def plot_scatter(df: pd.DataFrame, x: str, y: str, color: Optional[str], title: str) -> go.Figure:
    fig = px.scatter(df, x=x, y=y, color=color, color_discrete_sequence=PALETTE, opacity=0.7)
    return _style_fig(fig, title)


def render_chart_from_spec(spec: dict) -> Optional[go.Figure]:
    df = pd.DataFrame(spec.get("data") or [])
    if df.empty:
        return None
    ctype = spec.get("chart_type", "bar")
    x, y, title = spec.get("x"), spec.get("y"), spec.get("title", "Chart")
    if not x or not y or x not in df.columns or y not in df.columns:
        return None
    if ctype == "line":
        return plot_line(df, x, y, title)
    if ctype == "pie":
        return plot_pie(df, x, y, title)
    return plot_bar(df, x, y, title)
