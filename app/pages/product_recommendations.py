"""Page 4: Product Recommendations."""

from __future__ import annotations

import streamlit as st
from app.charts import plot_bar
from app.components import render_safe_csv_download
from app.database import run_cached_query


def render() -> None:
    st.header("Product Recommendations & Market Basket Analysis (FP-Growth)")
    st.info("Methodology Disclosure: This engine provides non-personalized order-level association rules (with popularity-based fallback). Only 0.80% of Olist orders span multiple categories, resulting in 0.0% held-out category Hit Rate@5.")
    try:
        lvl = st.selectbox("Recommendation Level", ["category", "product"])
        sources = run_cached_query(f"SELECT DISTINCT source_item FROM ml_product_recommendations WHERE level = '{lvl}' ORDER BY source_item")
        if not sources.empty:
            selected = st.selectbox("Select Source Item", sources["source_item"].tolist())
            safe_selected = str(selected).replace("'", "''")
            recs = run_cached_query(f"SELECT rank_order, recommended_item, score_type, support, confidence, lift FROM ml_product_recommendations WHERE level = '{lvl}' AND source_item = '{safe_selected}' ORDER BY rank_order")
            st.dataframe(recs, use_container_width=True)

        rules = run_cached_query("SELECT level, antecedents, consequents, support, confidence, lift FROM ml_association_rules ORDER BY lift DESC LIMIT 15")
        st.subheader("Top Association Rules (Support, Confidence, Lift)")
        st.dataframe(rules, use_container_width=True)
        if not rules.empty:
            st.plotly_chart(plot_bar(rules.head(10), "antecedents", "lift", "Top 10 Association Rules by Lift"), use_container_width=True)
        render_safe_csv_download(rules, "association_rules.csv")
    except Exception as exc:
        st.error(f"Unable to load recommendations: {exc}")
