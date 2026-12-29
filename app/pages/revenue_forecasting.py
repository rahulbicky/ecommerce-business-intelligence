"""Page 3: Revenue Forecasting."""

from __future__ import annotations

from pathlib import Path
import streamlit as st
from app.charts import plot_bar, plot_line
from app.components import render_safe_csv_download
from app.database import run_cached_query


def render() -> None:
    st.header("Revenue Forecasting (Historical Post-Aug 2018 Projections)")
    st.warning("Historical Dataset Notice: Olist data ends in 2018-10 (usable active window: 2017-01-05 to 2018-08-31). Forecasts represent historical post-2018-08-31 continuation, not live current-year sales.")
    try:
        metrics = run_cached_query("SELECT model_name, mae, rmse, wape, smape, is_best, train_start, train_end, test_start, test_end FROM ml_forecast_metrics ORDER BY rmse ASC")
        st.subheader("Chronological Out-of-Sample Model Comparison")
        st.dataframe(metrics, use_container_width=True)

        horizon = st.radio("Forecast Horizon", ["30d", "90d"], horizontal=True)
        fc = run_cached_query(f"SELECT forecast_date, model_name, predicted_revenue, lower_ci, upper_ci FROM ml_revenue_forecasts WHERE horizon_label = '{horizon}' ORDER BY forecast_date ASC")
        st.plotly_chart(plot_line(fc, "forecast_date", "predicted_revenue", f"Next {horizon} Daily Revenue Forecast (Post-2018-08-31)"), use_container_width=True)
        render_safe_csv_download(fc, f"revenue_forecast_{horizon}.csv")

        cat_fc = run_cached_query("SELECT product_category, ROUND(SUM(predicted_revenue), 2) AS forecast_30d_revenue FROM ml_category_forecasts GROUP BY product_category ORDER BY forecast_30d_revenue DESC")
        st.plotly_chart(plot_bar(cat_fc, "product_category", "forecast_30d_revenue", "Top 5 Categories — 30-Day Forecasted Revenue (BRL)"), use_container_width=True)

        avp = Path("reports/ml/figures/forecast_actual_vs_predicted.png")
        if avp.exists():
            st.image(str(avp), caption="Actual vs. Predicted Daily Revenue (August 2018 Holdout)", use_container_width=True)
    except Exception as exc:
        st.error(f"Unable to load forecasting data: {exc}")
