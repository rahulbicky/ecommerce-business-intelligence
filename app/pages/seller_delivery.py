"""Page 5: Seller and Delivery Analytics."""

from __future__ import annotations

import streamlit as st
from app.charts import plot_bar, plot_pie
from app.components import render_safe_csv_download
from app.database import run_cached_query


def render() -> None:
    st.header("Seller, Payment & Delivery Analytics")
    try:
        c1, c2 = st.columns(2)
        sellers = run_cached_query("""
            SELECT s.seller_id, s.seller_state, COUNT(DISTINCT foi.order_id) AS orders,
                   ROUND(SUM(foi.allocated_payment_value), 2) AS revenue, ROUND(SUM(foi.freight_value), 2) AS freight
            FROM fact_order_items foi JOIN dim_sellers s ON foi.seller_id = s.seller_id
            WHERE foi.is_valid_order = 1 GROUP BY s.seller_id, s.seller_state ORDER BY revenue DESC LIMIT 10
        """)
        c1.plotly_chart(plot_bar(sellers, "seller_id", "revenue", "Top 10 Sellers by Allocated Revenue (BRL)"), use_container_width=True)

        pays = run_cached_query("""
            SELECT p.payment_type, COUNT(DISTINCT p.order_id) AS orders, ROUND(SUM(p.payment_value), 2) AS total_value,
                   ROUND(AVG(p.payment_installments), 2) AS avg_installments
            FROM payments p JOIN fact_orders fo ON p.order_id = fo.order_id
            WHERE fo.is_valid_order = 1 GROUP BY p.payment_type ORDER BY total_value DESC
        """)
        c2.plotly_chart(plot_pie(pays, "payment_type", "total_value", "Revenue by Payment Method"), use_container_width=True)

        deliv = run_cached_query("""
            SELECT c.customer_state, COUNT(*) AS delivered_orders, ROUND(AVG(fo.delivery_days), 2) AS avg_delivery_days,
                   ROUND((SUM(fo.is_late_delivery) / NULLIF(COUNT(*), 0)) * 100, 2) AS late_delivery_pct
            FROM fact_orders fo JOIN dim_customers c ON fo.customer_id = c.customer_id
            WHERE fo.is_valid_order = 1 AND fo.delivery_days IS NOT NULL
            GROUP BY c.customer_state ORDER BY late_delivery_pct DESC LIMIT 15
        """)
        st.plotly_chart(plot_bar(deliv, "customer_state", "late_delivery_pct", "Late Delivery Rate (%) by Customer State"), use_container_width=True)
        render_safe_csv_download(deliv, "delivery_sla_by_state.csv")
    except Exception as exc:
        st.error(f"Unable to load seller & delivery analytics: {exc}")
