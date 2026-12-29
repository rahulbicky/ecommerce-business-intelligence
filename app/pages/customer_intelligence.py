"""Page 2: Customer Intelligence."""

from __future__ import annotations

from pathlib import Path
import plotly.express as px
import streamlit as st
from app.charts import CARD_BG, PALETTE, plot_bar
from app.components import render_safe_csv_download
from app.database import run_cached_query


def render() -> None:
    st.header("Customer Intelligence (SQL RFM & ML K-Means)")
    try:
        ml_sum = run_cached_query("SELECT segment_label, customer_count, customer_share_pct, avg_recency_days, avg_frequency, avg_monetary, total_revenue, recommendation FROM ml_customer_segment_summary ORDER BY customer_count DESC")
        sql_rfm = run_cached_query("SELECT rfm_segment, COUNT(*) AS customers, ROUND(AVG(monetary), 2) AS avg_spend FROM vw_bi_rfm_customers GROUP BY rfm_segment ORDER BY customers DESC")

        c1, c2 = st.columns(2)
        c1.plotly_chart(plot_bar(ml_sum, "segment_label", "customer_count", "ML K-Means Segments (K=3, Silhouette 0.4021)"), use_container_width=True)
        c2.plotly_chart(plot_bar(sql_rfm, "rfm_segment", "customers", "Traditional SQL RFM Segments"), use_container_width=True)

        st.subheader("ML Cluster Profiles & Business Recommendations")
        st.dataframe(ml_sum, use_container_width=True)
        render_safe_csv_download(ml_sum, "ml_segment_summary.csv")

        pca_img = Path("reports/ml/figures/segmentation_pca_clusters.png")
        if pca_img.exists():
            st.subheader("2D PCA Cluster Visualization")
            st.image(str(pca_img), use_container_width=True)

        st.subheader("Monthly Cohort Retention Matrix (%)")
        coh = run_cached_query("SELECT cohort_month, months_since_first, retention_pct FROM vw_bi_cohort_retention ORDER BY cohort_month, months_since_first LIMIT 200")
        if not coh.empty:
            piv = coh.pivot(index="cohort_month", columns="months_since_first", values="retention_pct")
            fig = px.imshow(piv, color_continuous_scale="YlOrRd", aspect="auto", title="Cohort Retention Heatmap (%)")
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG, font=dict(color="#FFFFFF"))
            st.plotly_chart(fig, use_container_width=True)
    except Exception as exc:
        st.error(f"Unable to load customer intelligence data: {exc}")
