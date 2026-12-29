"""
ml/revenue_forecasting.py
-------------------------
Reproducible chronological time-series forecasting pipeline on historical Olist
valid-order revenue:
  - Builds continuous daily & monthly series and isolates complete active window
  - Chronological train/test split + 3-fold rolling-origin validation (no leakage)
  - Compares Naive, MovingAverage_7D, SeasonalNaive_7D, SARIMAX, and Prophet
  - Evaluates with MAE, RMSE, MAPE, WAPE, and sMAPE
  - Generates 30-day, 90-day, and top-5 category forecasts following final usable date
  - Saves charts, joblib model artifact, JSON metrics, and MySQL tables
"""

from __future__ import annotations

import json
import logging
import os
import warnings
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from ml.config import (
    FIGURES_DIR,
    METRICS_DIR,
    MODELS_DIR,
    MODEL_VERSION,
    ensure_directories,
    get_mysql_connection,
)
from ml.data_loader import load_category_daily_revenue, load_daily_revenue_series
from ml.evaluation import compute_forecast_metrics

warnings.filterwarnings("ignore")
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)

# Usable continuous daily operating window (excludes sparse 2016 launch & Sep-Oct 2018 wind-down)
USABLE_START_DATE = "2017-01-05"
USABLE_END_DATE = "2018-08-31"
TEST_HORIZON_DAYS = 31


def prepare_continuous_daily_series(
    raw_df: pd.DataFrame,
    start_date: str = USABLE_START_DATE,
    end_date: str = USABLE_END_DATE,
) -> pd.DataFrame:
    """Reindex daily series to a continuous calendar spine over the usable window."""
    df = raw_df.copy()
    df["ds"] = pd.to_datetime(df["ds"])
    full_idx = pd.date_range(start=start_date, end=end_date, freq="D")
    df = df.set_index("ds").reindex(full_idx).fillna({"y": 0.0, "orders": 0}).reset_index()
    df = df.rename(columns={"index": "ds"})
    return df


def chronological_split(df: pd.DataFrame, test_days: int = TEST_HORIZON_DAYS) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Strict chronological split (no random shuffling, prevents future leakage)."""
    if len(df) <= test_days + 14:
        raise ValueError(f"Insufficient observations ({len(df)}) for {test_days}-day test split.")
    split_idx = len(df) - test_days
    return df.iloc[:split_idx].copy(), df.iloc[split_idx:].copy()


def _predict_naive(train_y: np.ndarray, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    pred = np.full(horizon, float(train_y[-1]))
    std = float(np.std(np.diff(train_y))) if len(train_y) > 1 else 0.0
    z = 1.96 * std * np.sqrt(np.arange(1, horizon + 1))
    return pred, np.maximum(0.0, pred - z), pred + z


def _predict_ma7(train_y: np.ndarray, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    val = float(np.mean(train_y[-7:]))
    pred = np.full(horizon, val)
    std = float(np.std(train_y[-28:])) if len(train_y) >= 28 else float(np.std(train_y))
    return pred, np.maximum(0.0, pred - 1.96 * std), pred + 1.96 * std


def _predict_seasonal_naive7(train_y: np.ndarray, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    last_week = train_y[-7:]
    pred = np.array([float(last_week[i % 7]) for i in range(horizon)])
    diffs = train_y[7:] - train_y[:-7] if len(train_y) > 7 else np.array([0.0])
    std = float(np.std(diffs))
    return pred, np.maximum(0.0, pred - 1.96 * std), pred + 1.96 * std


def _predict_sarimax(train_y: np.ndarray, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Any]:
    model = SARIMAX(
        train_y,
        order=(1, 1, 1),
        seasonal_order=(1, 1, 1, 7),
        enforce_stationarity=False,
        enforce_invertibility=False,
    )
    fit = model.fit(disp=False, maxiter=50)
    fc = fit.get_forecast(steps=horizon)
    mean = np.maximum(0.0, np.asarray(fc.predicted_mean, dtype=float))
    ci = np.asarray(fc.conf_int(alpha=0.05), dtype=float)
    lower = np.maximum(0.0, ci[:, 0])
    upper = np.maximum(mean, ci[:, 1])
    return mean, lower, upper, fit


def _predict_holt_winters(train_y: np.ndarray, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Any]:
    model = ExponentialSmoothing(
        train_y,
        trend="add",
        seasonal="add",
        seasonal_periods=7,
    )
    fit = model.fit(optimized=True)
    mean = np.maximum(0.0, np.asarray(fit.forecast(horizon), dtype=float))
    resid_std = float(np.std(fit.resid)) if hasattr(fit, "resid") else float(np.std(train_y))
    z = 1.96 * resid_std * np.sqrt(1 + np.arange(1, horizon + 1) * 0.05)
    return mean, np.maximum(0.0, mean - z), mean + z, fit


def _predict_prophet(train_df: pd.DataFrame, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Any]:
    import cmdstanpy
    cmdstanpy.cmdstan_path()  # Raises ValueError immediately if CmdStan is not installed
    from prophet import Prophet

    m = Prophet(weekly_seasonality=True, yearly_seasonality=True, daily_seasonality=False)
    m.fit(train_df[["ds", "y"]])
    future = m.make_future_dataframe(periods=horizon, freq="D", include_history=False)
    fc = m.predict(future)
    mean = np.maximum(0.0, fc["yhat"].to_numpy(dtype=float))
    lower = np.maximum(0.0, fc["yhat_lower"].to_numpy(dtype=float))
    upper = np.maximum(mean, fc["yhat_upper"].to_numpy(dtype=float))
    return mean, lower, upper, m


def evaluate_models_chronological(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, np.ndarray]]:
    """Train all candidate models on `train_df` and evaluate on `test_df`."""
    train_y = train_df["y"].to_numpy(dtype=float)
    test_y = test_df["y"].to_numpy(dtype=float)
    h = len(test_df)

    preds: Dict[str, np.ndarray] = {}
    metrics_rows: List[Dict[str, Any]] = []

    p_naive, _, _ = _predict_naive(train_y, h)
    preds["Naive"] = p_naive

    p_ma7, _, _ = _predict_ma7(train_y, h)
    preds["MovingAverage_7D"] = p_ma7

    p_sn7, _, _ = _predict_seasonal_naive7(train_y, h)
    preds["SeasonalNaive_7D"] = p_sn7

    p_sar, _, _, _ = _predict_sarimax(train_y, h)
    preds["SARIMAX(1,1,1)(1,1,1,7)"] = p_sar

    p_hw, _, _, _ = _predict_holt_winters(train_y, h)
    preds["HoltWinters_7D"] = p_hw

    if os.getenv("ENABLE_PROPHET") == "1":
        try:
            p_prop, _, _, _ = _predict_prophet(train_df, h)
            preds["Prophet"] = p_prop
        except Exception:
            pass

    for name, yhat in preds.items():
        m = compute_forecast_metrics(test_y, yhat)
        metrics_rows.append({"model_name": name, **m})

    metrics_df = pd.DataFrame(metrics_rows).sort_values("rmse", ascending=True).reset_index(drop=True)
    metrics_df["is_best"] = 0
    metrics_df.loc[0, "is_best"] = 1
    return metrics_df, preds


def rolling_origin_validation(df: pd.DataFrame, n_folds: int = 3, horizon: int = 30) -> pd.DataFrame:
    """3-fold rolling-origin out-of-sample evaluation for baseline vs SARIMAX."""
    rows: List[Dict[str, Any]] = []
    n = len(df)
    for fold in range(n_folds):
        cutoff = n - (n_folds - fold) * horizon
        if cutoff < 90:
            continue
        tr = df.iloc[:cutoff]
        te = df.iloc[cutoff : cutoff + horizon]
        tr_y = tr["y"].to_numpy(dtype=float)
        te_y = te["y"].to_numpy(dtype=float)

        sn_pred, _, _ = _predict_seasonal_naive7(tr_y, len(te))
        sar_pred, _, _, _ = _predict_sarimax(tr_y, len(te))
        rows.append({"fold": fold + 1, "model_name": "SeasonalNaive_7D", **compute_forecast_metrics(te_y, sn_pred)})
        rows.append({"fold": fold + 1, "model_name": "SARIMAX(1,1,1)(1,1,1,7)", **compute_forecast_metrics(te_y, sar_pred)})
    return pd.DataFrame(rows)


def forecast_with_model(full_df: pd.DataFrame, model_name: str, horizon: int) -> pd.DataFrame:
    """Refit selected model on full usable series and forecast `horizon` days forward."""
    y = full_df["y"].to_numpy(dtype=float)
    last_date = full_df["ds"].max()
    future_dates = pd.date_range(start=last_date + pd.Timedelta(days=1), periods=horizon, freq="D")

    if model_name == "Naive":
        yhat, lo, hi = _predict_naive(y, horizon)
    elif model_name == "MovingAverage_7D":
        yhat, lo, hi = _predict_ma7(y, horizon)
    elif model_name == "SeasonalNaive_7D":
        yhat, lo, hi = _predict_seasonal_naive7(y, horizon)
    elif model_name == "HoltWinters_7D":
        yhat, lo, hi, _ = _predict_holt_winters(y, horizon)
    elif model_name == "Prophet":
        yhat, lo, hi, _ = _predict_prophet(full_df, horizon)
    else:
        yhat, lo, hi, _ = _predict_sarimax(y, horizon)

    return pd.DataFrame(
        {
            "forecast_date": future_dates,
            "predicted_revenue": np.round(yhat, 2),
            "lower_ci": np.round(lo, 2),
            "upper_ci": np.round(hi, 2),
        }
    )


def generate_forecast_charts(
    full_df: pd.DataFrame,
    test_df: pd.DataFrame,
    preds: Dict[str, np.ndarray],
    metrics_df: pd.DataFrame,
    fc_90: pd.DataFrame,
    best_model: str,
) -> List[str]:
    saved: List[str] = []

    # 1. Historical Daily Revenue Trend
    plt.figure(figsize=(10, 4.2))
    plt.plot(full_df["ds"], full_df["y"], color="#38BDF8", alpha=0.65, label="Daily Revenue")
    plt.plot(full_df["ds"], full_df["y"].rolling(14).mean(), color="#FF7900", linewidth=2, label="14-Day Moving Avg")
    plt.title(f"Historical Daily Valid Revenue ({USABLE_START_DATE} to {USABLE_END_DATE})")
    plt.ylabel("Revenue (BRL)")
    plt.legend(); plt.grid(True, alpha=0.25)
    p1 = FIGURES_DIR / "forecast_historical_trend.png"
    plt.tight_layout(); plt.savefig(p1, dpi=150); plt.close()
    saved.append(str(p1))

    # 2. Actual vs Predicted (Test Set)
    plt.figure(figsize=(10, 4.2))
    plt.plot(test_df["ds"], test_df["y"], marker="o", color="#FFFFFF" if False else "#0F172A", linewidth=2, label="Actual")
    plt.plot(test_df["ds"], preds[best_model], marker="s", color="#FF7900", linewidth=2, label=f"Best: {best_model}")
    if "SeasonalNaive_7D" in preds and best_model != "SeasonalNaive_7D":
        plt.plot(test_df["ds"], preds["SeasonalNaive_7D"], linestyle="--", color="#38BDF8", label="SeasonalNaive_7D")
    plt.title("Out-of-Sample Evaluation: Actual vs. Predicted Daily Revenue")
    plt.ylabel("Revenue (BRL)")
    plt.legend(); plt.grid(True, alpha=0.25)
    p2 = FIGURES_DIR / "forecast_actual_vs_predicted.png"
    plt.tight_layout(); plt.savefig(p2, dpi=150); plt.close()
    saved.append(str(p2))

    # 3. Model RMSE Comparison
    plt.figure(figsize=(8.5, 4.2))
    ordered = metrics_df.sort_values("rmse", ascending=True)
    plt.barh(ordered["model_name"], ordered["rmse"], color="#FF7900")
    plt.title("Forecasting Model Comparison (Out-of-Sample RMSE, Lower = Better)")
    plt.xlabel("RMSE (BRL)")
    p3 = FIGURES_DIR / "forecast_model_comparison.png"
    plt.tight_layout(); plt.savefig(p3, dpi=150); plt.close()
    saved.append(str(p3))

    # 4. Next 30/90-Day Forecast Following Final Usable Observation
    recent = full_df.tail(60)
    plt.figure(figsize=(10, 4.5))
    plt.plot(recent["ds"], recent["y"], color="#38BDF8", label="Last 60 Usable Days (Actual)")
    plt.plot(fc_90["forecast_date"], fc_90["predicted_revenue"], color="#FF7900", linewidth=2, label=f"90-Day Forecast ({best_model})")
    plt.fill_between(fc_90["forecast_date"], fc_90["lower_ci"], fc_90["upper_ci"], color="#FF7900", alpha=0.2, label="95% CI")
    plt.axvline(full_df["ds"].max(), color="#94A3B8", linestyle="--")
    plt.title("Post-Dataset 30-Day & 90-Day Revenue Forecast (From 2018-09-01)")
    plt.ylabel("Revenue (BRL)")
    plt.legend(); plt.grid(True, alpha=0.25)
    p4 = FIGURES_DIR / "forecast_30d_90d.png"
    plt.tight_layout(); plt.savefig(p4, dpi=150); plt.close()
    saved.append(str(p4))

    return saved


def persist_forecasts_to_mysql(
    conn: Any,
    metrics_df: pd.DataFrame,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    fc_30: pd.DataFrame,
    fc_90: pd.DataFrame,
    cat_fc: pd.DataFrame,
    best_model: str,
) -> None:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM ml_forecast_metrics")
        cur.execute("DELETE FROM ml_revenue_forecasts")
        cur.execute("DELETE FROM ml_category_forecasts")

        m_sql = """
        INSERT INTO ml_forecast_metrics
            (model_name, granularity, mae, rmse, mape, wape, smape, is_best,
             train_start, train_end, test_start, test_end, model_version, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        m_rows = [
            (
                r.model_name,
                "daily",
                float(r.mae),
                float(r.rmse),
                float(r.mape) if pd.notna(r.mape) else None,
                float(r.wape),
                float(r.smape),
                int(r.is_best),
                train_df["ds"].min().strftime("%Y-%m-%d"),
                train_df["ds"].max().strftime("%Y-%m-%d"),
                test_df["ds"].min().strftime("%Y-%m-%d"),
                test_df["ds"].max().strftime("%Y-%m-%d"),
                MODEL_VERSION,
                now_str,
            )
            for r in metrics_df.itertuples(index=False)
        ]
        cur.executemany(m_sql, m_rows)

        f_sql = """
        INSERT INTO ml_revenue_forecasts
            (granularity, horizon_label, forecast_date, model_name,
             predicted_revenue, lower_ci, upper_ci, model_version, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        f_rows = [
            ("daily", "30d", r.forecast_date.strftime("%Y-%m-%d"), best_model, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
            for r in fc_30.itertuples(index=False)
        ] + [
            ("daily", "90d", r.forecast_date.strftime("%Y-%m-%d"), best_model, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
            for r in fc_90.itertuples(index=False)
        ]
        cur.executemany(f_sql, f_rows)

        if not cat_fc.empty:
            c_sql = """
            INSERT INTO ml_category_forecasts
                (product_category, forecast_date, model_name,
                 predicted_revenue, lower_ci, upper_ci, model_version, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """
            c_rows = [
                (r.product_category, r.forecast_date.strftime("%Y-%m-%d"), r.model_name, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
                for r in cat_fc.itertuples(index=False)
            ]
            cur.executemany(c_sql, c_rows)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def run_revenue_forecasting(conn: Any = None, persist: bool = True) -> Dict[str, Any]:
    ensure_directories()
    own_conn = conn is None
    if own_conn:
        conn = get_mysql_connection()

    try:
        raw_daily = load_daily_revenue_series(conn)
        full_df = prepare_continuous_daily_series(raw_daily)
        train_df, test_df = chronological_split(full_df, TEST_HORIZON_DAYS)

        metrics_df, preds = evaluate_models_chronological(train_df, test_df)
        best_model = str(metrics_df.iloc[0]["model_name"])
        ro_df = rolling_origin_validation(full_df, n_folds=3, horizon=30)

        fc_90 = forecast_with_model(full_df, best_model, 90)
        fc_30 = fc_90.iloc[:30].copy()

        # Category-level 30-day forecasts for top 5 categories
        cat_raw = load_category_daily_revenue(conn, top_n_categories=5)
        cat_fc_parts: List[pd.DataFrame] = []
        for cat_name, grp in cat_raw.groupby("product_category"):
            c_df = prepare_continuous_daily_series(grp[["ds", "y"]])
            c_fc = forecast_with_model(c_df, "SeasonalNaive_7D", 30)
            c_fc["product_category"] = cat_name
            c_fc["model_name"] = "SeasonalNaive_7D"
            cat_fc_parts.append(c_fc)
        cat_fc = pd.concat(cat_fc_parts, ignore_index=True) if cat_fc_parts else pd.DataFrame()

        charts = generate_forecast_charts(full_df, test_df, preds, metrics_df, fc_90, best_model)
        joblib.dump(
            {"best_model": best_model, "usable_window": (USABLE_START_DATE, USABLE_END_DATE), "last_train_values": full_df.tail(30).to_dict()},
            MODELS_DIR / "revenue_forecasting_best.joblib",
        )

        report = {
            "usable_window": {"start": USABLE_START_DATE, "end": USABLE_END_DATE, "days": len(full_df)},
            "train_range": {"start": train_df["ds"].min().strftime("%Y-%m-%d"), "end": train_df["ds"].max().strftime("%Y-%m-%d"), "days": len(train_df)},
            "test_range": {"start": test_df["ds"].min().strftime("%Y-%m-%d"), "end": test_df["ds"].max().strftime("%Y-%m-%d"), "days": len(test_df)},
            "best_model": best_model,
            "model_metrics": metrics_df.to_dict(orient="records"),
            "rolling_origin_summary": ro_df.groupby("model_name")[["mae", "rmse", "wape", "smape"]].mean().round(2).to_dict(orient="index") if not ro_df.empty else {},
            "forecast_30d_total": round(float(fc_30["predicted_revenue"].sum()), 2),
            "forecast_90d_total": round(float(fc_90["predicted_revenue"].sum()), 2),
            "limitations": "Olist spans 2016-09 to 2018-10 with sparse launch months in 2016 and an abrupt order drop after 2018-08-31. Forecasts are conditioned on the active 2017-01-05..2018-08-31 window and project post-2018-08-31 historical continuation, not current live sales.",
            "charts": charts,
        }
        (METRICS_DIR / "revenue_forecasting_metrics.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )

        if persist:
            persist_forecasts_to_mysql(conn, metrics_df, train_df, test_df, fc_30, fc_90, cat_fc, best_model)

        return report
    finally:
        if own_conn:
            conn.close()


if __name__ == "__main__":
    res = run_revenue_forecasting()
    print(f"Forecasting complete: best={res['best_model']}, 30d_total={res['forecast_30d_total']}")
