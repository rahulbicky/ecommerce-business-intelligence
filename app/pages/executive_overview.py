"""Page 1: Executive Overview."""

from __future__ import annotations

import streamlit as st
from app.charts import plot_bar, plot_line
from app.components import render_kpi_row, render_safe_csv_download
from app.database import run_cached_query


def render() -> None:
    st.header("Executive Overview")
    try:
        kpi_df = run_cached_query("""
            SELECT COUNT(*) AS total_orders,
                   COUNT(DISTINCT customer_unique_id) AS unique_customers,
                   ROUND(SUM(total_payment_value), 2) AS total_revenue,
                   ROUND(AVG(total_payment_value), 2) AS aov,
                   ROUND((1 - (SUM(CASE WHEN delivery_days IS NOT NULL THEN is_late_delivery ELSE 0 END)
                         / NULLIF(SUM(CASE WHEN delivery_days IS NOT NULL THEN 1 ELSE 0 END), 0))) * 100, 2) AS on_time_pct
            FROM fact_orders
            WHERE is_valid_order = 1
        """)
        rep_df = run_cached_query("""
            WITH c AS (SELECT customer_unique_id, COUNT(DISTINCT order_id) AS n FROM fact_orders WHERE is_valid_order = 1 GROUP BY customer_unique_id)
            SELECT ROUND((SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)) * 100, 2) AS repeat_pct FROM c
        """)
        r = kpi_df.iloc[0]
        repeat_pct = float(rep_df.iloc[0]["repeat_pct"])
        render_kpi_row([
            ("Total Revenue", f"R$ {float(r['total_revenue']):,.2f}"),
            ("Total Orders", f"{int(r['total_orders']):,}"),
            ("Unique Customers", f"{int(r['unique_customers']):,}"),
            ("Avg Order Value", f"R$ {float(r['aov']):,.2f}"),
            ("Repeat Rate", f"{repeat_pct:.2f}%"),
            ("On-Time Delivery", f"{float(r['on_time_pct']):.2f}%"),
        ])

        c1, c2 = st.columns(2)
        monthly = run_cached_query("""
            SELECT d.year_month_str, ROUND(SUM(fo.total_payment_value), 2) AS revenue
            FROM fact_orders fo JOIN dim_date d ON fo.order_date_key = d.date_key
            WHERE fo.is_valid_order = 1 GROUP BY d.year_month_str ORDER BY d.year_month_str
        """)
        c1.plotly_chart(plot_line(monthly, "year_month_str", "revenue", "Monthly Revenue Trend (BRL)"), use_container_width=True)

        cats = run_cached_query("""
            SELECT p.product_category, ROUND(SUM(foi.allocated_payment_value), 2) AS revenue
            FROM fact_order_items foi JOIN dim_products p ON foi.product_id = p.product_id
            WHERE foi.is_valid_order = 1 GROUP BY p.product_category ORDER BY revenue DESC LIMIT 10
        """)
        c2.plotly_chart(plot_bar(cats.iloc[::-1], "revenue", "product_category", "Top 10 Product Categories (BRL)", orientation="h"), use_container_width=True)

        states = run_cached_query("""
            SELECT c.customer_state, ROUND(SUM(fo.total_payment_value), 2) AS revenue, COUNT(DISTINCT fo.order_id) AS orders
            FROM fact_orders fo JOIN dim_customers c ON fo.customer_id = c.customer_id
            WHERE fo.is_valid_order = 1 GROUP BY c.customer_state ORDER BY revenue DESC LIMIT 10
        """)
        st.plotly_chart(plot_bar(states, "customer_state", "revenue", "Top 10 States by Revenue (BRL)"), use_container_width=True)
        render_safe_csv_download(states, "top_states_revenue.csv")

        st.info("Key Insights: `SP`, `RJ`, and `MG` drive the majority of revenue; `HEALTH_BEAUTY` and `WATCHES_GIFTS` lead category sales, while repeat purchase rate sits at 3.04%.")
    except Exception as exc:
        st.error(f"Database unavailable: {exc}")
