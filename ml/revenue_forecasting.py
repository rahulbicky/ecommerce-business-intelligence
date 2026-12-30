"""
ml/revenue_forecasting.py
-------------------------
Reproducible chronological time-series forecasting pipeline on historical Olist
valid-order revenue:
  - Preserves original full-holdout (2018-08-01..2018-08-31) as reference
  - Documents Aug 25-31, 2018 wind-down cliff and uses FORECAST_CUTOFF_DATE=2018-08-22
  - Evaluates Naive, MovingAverage_7D, SeasonalNaive_7D, SARIMAX, SARIMAX_EXOG
    (weekday + Black Friday), and HoltWinters_7D under identical rolling-origin
    validation and chronological holdout
  - Implements both Daily and Weekly (W-MON) forecasting
  - Updates ml_forecast_metrics, ml_revenue_forecasts, ml_category_forecasts,
    charts, joblib artifact, and revenue_forecasting_metrics.json
"""

from __future__ import annotations

import json
import logging
import os
import warnings
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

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

# Full active window (retained for reference evaluation) vs forecasting cutoff
# excluding the late-August 2018 marketplace wind-down cliff (Aug 25-31 drop).
USABLE_START_DATE = "2017-01-05"
USABLE_END_DATE = "2018-08-31"
FORECAST_CUTOFF_DATE = "2018-08-22"
BLACK_FRIDAY_DATE = "2017-11-24"
TEST_HORIZON_DAYS = 31


def prepare_continuous_daily_series(
    raw_df: pd.DataFrame,
    start_date: str = USABLE_START_DATE,
    end_date: str = USABLE_END_DATE,
) -> pd.DataFrame:
    """Reindex daily series to a continuous calendar spine over the window."""
    df = raw_df.copy()
    df["ds"] = pd.to_datetime(df["ds"])
    full_idx = pd.date_range(start=start_date, end=end_date, freq="D")
    df = df.set_index("ds").reindex(full_idx).fillna({"y": 0.0, "orders": 0}).reset_index()
    df = df.rename(columns={"index": "ds"})
    return df


def _build_daily_exog(dates: pd.Series | pd.DatetimeIndex) -> np.ndarray:
    dt = pd.DatetimeIndex(pd.to_datetime(dates))
    is_weekend = dt.dayofweek.isin([5, 6]).astype(float)
    is_bf = (dt.strftime("%Y-%m-%d") == BLACK_FRIDAY_DATE).astype(float)
    return np.column_stack([is_weekend, is_bf])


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


def _predict_sarimax(
    train_y: np.ndarray,
    horizon: int,
    exog_train: Optional[np.ndarray] = None,
    exog_future: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Any]:
    model = SARIMAX(
        train_y,
        exog=exog_train,
        order=(1, 1, 1),
        seasonal_order=(1, 1, 1, 7),
        enforce_stationarity=False,
        enforce_invertibility=False,
    )
    fit = model.fit(disp=False, maxiter=50)
    fc = fit.get_forecast(steps=horizon, exog=exog_future)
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
    cmdstanpy.cmdstan_path()
    from prophet import Prophet

    m = Prophet(weekly_seasonality=True, yearly_seasonality=True, daily_seasonality=False)
    m.fit(train_df[["ds", "y"]])
    future = m.make_future_dataframe(periods=horizon, freq="D", include_history=False)
    fc = m.predict(future)
    mean = np.maximum(0.0, fc["yhat"].to_numpy(dtype=float))
    lower = np.maximum(0.0, fc["yhat_lower"].to_numpy(dtype=float))
    upper = np.maximum(mean, fc["yhat_upper"].to_numpy(dtype=float))
    return mean, lower, upper, m


def _evaluate_candidate_set(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    train_y = train_df["y"].to_numpy(dtype=float)
    h = len(test_df)
    preds: Dict[str, np.ndarray] = {}

    preds["Naive"], _, _ = _predict_naive(train_y, h)
    preds["MovingAverage_7D"], _, _ = _predict_ma7(train_y, h)
    preds["SeasonalNaive_7D"], _, _ = _predict_seasonal_naive7(train_y, h)
    preds["SARIMAX(1,1,1)(1,1,1,7)"], _, _, _ = _predict_sarimax(train_y, h)
    preds["SARIMAX_EXOG(wknd+bf)"], _, _, _ = _predict_sarimax(
        train_y,
        h,
        exog_train=_build_daily_exog(train_df["ds"]),
        exog_future=_build_daily_exog(test_df["ds"]),
    )
    preds["HoltWinters_7D"], _, _, _ = _predict_holt_winters(train_y, h)

    if os.getenv("ENABLE_PROPHET") == "1":
        try:
            preds["Prophet"], _, _, _ = _predict_prophet(train_df, h)
        except Exception:
            pass
    return preds


def evaluate_models_chronological(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, np.ndarray]]:
    """Train all candidate models on `train_df` and evaluate on `test_df`."""
    test_y = test_df["y"].to_numpy(dtype=float)
    preds = _evaluate_candidate_set(train_df, test_df)
    metrics_rows = [{"model_name": name, **compute_forecast_metrics(test_y, yhat)} for name, yhat in preds.items()]
    metrics_df = pd.DataFrame(metrics_rows).sort_values("rmse", ascending=True).reset_index(drop=True)
    metrics_df["is_best"] = 0
    metrics_df.loc[0, "is_best"] = 1
    return metrics_df, preds


def rolling_origin_validation(df: pd.DataFrame, n_folds: int = 3, horizon: int = 30) -> pd.DataFrame:
    """3-fold rolling-origin out-of-sample evaluation across ALL candidate daily models."""
    rows: List[Dict[str, Any]] = []
    n = len(df)
    for fold in range(n_folds):
        cutoff = n - (n_folds - fold) * horizon
        if cutoff < 90:
            continue
        tr = df.iloc[:cutoff]
        te = df.iloc[cutoff : cutoff + horizon]
        te_y = te["y"].to_numpy(dtype=float)
        preds = _evaluate_candidate_set(tr, te)
        for name, yhat in preds.items():
            rows.append({"fold": fold + 1, "model_name": name, **compute_forecast_metrics(te_y, yhat)})
    return pd.DataFrame(rows)


def evaluate_and_forecast_weekly(cutoff_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, str, pd.DataFrame]:
    """Aggregate to complete Mondays-start weeks (W-MON), evaluate, and forecast 13 weeks."""
    wk = cutoff_df.set_index("ds")["y"].resample("W-MON").sum().reset_index()
    # Drop final partial week if cutoff_df end isn't Sunday
    if len(wk) > 20:
        wk = wk.iloc[:-1].copy()

    test_w = 4
    tr_w = wk.iloc[:-test_w].copy()
    te_w = wk.iloc[-test_w:].copy()
    tr_y = tr_w["y"].to_numpy(dtype=float)
    te_y = te_w["y"].to_numpy(dtype=float)

    def _wk_preds(y_arr: np.ndarray, h_w: int) -> Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]:
        out: Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        out["Naive_Weekly"] = _predict_naive(y_arr, h_w)
        ma4 = np.full(h_w, float(np.mean(y_arr[-4:])))
        std4 = float(np.std(y_arr[-12:])) if len(y_arr) >= 12 else float(np.std(y_arr))
        out["MovingAverage_4W"] = (ma4, np.maximum(0.0, ma4 - 1.96 * std4), ma4 + 1.96 * std4)
        mod = SARIMAX(y_arr, order=(1, 1, 1), enforce_stationarity=False, enforce_invertibility=False)
        fit = mod.fit(disp=False, maxiter=50)
        fc = fit.get_forecast(steps=h_w)
        m = np.maximum(0.0, np.asarray(fc.predicted_mean, dtype=float))
        ci = np.asarray(fc.conf_int(alpha=0.05), dtype=float)
        out["SARIMA_Weekly(1,1,1)"] = (m, np.maximum(0.0, ci[:, 0]), np.maximum(m, ci[:, 1]))
        return out

    hold_preds = _wk_preds(tr_y, test_w)
    m_rows = [{"model_name": k, **compute_forecast_metrics(te_y, v[0])} for k, v in hold_preds.items()]
    wk_metrics = pd.DataFrame(m_rows).sort_values("rmse", ascending=True).reset_index(drop=True)
    wk_metrics["is_best"] = 0
    wk_metrics.loc[0, "is_best"] = 1
    best_wk = str(wk_metrics.iloc[0]["model_name"])

    full_y = wk["y"].to_numpy(dtype=float)
    yhat, lo, hi = _wk_preds(full_y, 13)[best_wk]
    last_w = wk["ds"].max()
    future_weeks = pd.date_range(start=last_w + pd.Timedelta(weeks=1), periods=13, freq="W-MON")
    fc_13w = pd.DataFrame(
        {
            "forecast_date": future_weeks,
            "predicted_revenue": np.round(yhat, 2),
            "lower_ci": np.round(lo, 2),
            "upper_ci": np.round(hi, 2),
        }
    )
    return wk_metrics, fc_13w, best_wk, wk


def forecast_with_model(full_df: pd.DataFrame, model_name: str, horizon: int) -> pd.DataFrame:
    """Refit selected model on `full_df` and forecast `horizon` days forward."""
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
    elif model_name == "SARIMAX_EXOG(wknd+bf)":
        yhat, lo, hi, _ = _predict_sarimax(
            y,
            horizon,
            exog_train=_build_daily_exog(full_df["ds"]),
            exog_future=_build_daily_exog(pd.Series(future_dates)),
        )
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

    plt.figure(figsize=(10, 4.2))
    plt.plot(full_df["ds"], full_df["y"], color="#38BDF8", alpha=0.65, label="Daily Revenue")
    plt.plot(full_df["ds"], full_df["y"].rolling(14).mean(), color="#FF7900", linewidth=2, label="14-Day Moving Avg")
    plt.title(f"Historical Daily Valid Revenue ({USABLE_START_DATE} to {FORECAST_CUTOFF_DATE})")
    plt.ylabel("Revenue (BRL)")
    plt.legend(); plt.grid(True, alpha=0.25)
    p1 = FIGURES_DIR / "forecast_historical_trend.png"
    plt.tight_layout(); plt.savefig(p1, dpi=150); plt.close()
    saved.append(str(p1))

    plt.figure(figsize=(10, 4.2))
    plt.plot(test_df["ds"], test_df["y"], marker="o", color="#0F172A", linewidth=2, label="Actual")
    plt.plot(test_df["ds"], preds[best_model], marker="s", color="#FF7900", linewidth=2, label=f"Best: {best_model}")
    if "SeasonalNaive_7D" in preds and best_model != "SeasonalNaive_7D":
        plt.plot(test_df["ds"], preds["SeasonalNaive_7D"], linestyle="--", color="#38BDF8", label="SeasonalNaive_7D")
    plt.title("Out-of-Sample Evaluation: Actual vs. Predicted Daily Revenue")
    plt.ylabel("Revenue (BRL)")
    plt.legend(); plt.grid(True, alpha=0.25)
    p2 = FIGURES_DIR / "forecast_actual_vs_predicted.png"
    plt.tight_layout(); plt.savefig(p2, dpi=150); plt.close()
    saved.append(str(p2))

    plt.figure(figsize=(8.5, 4.2))
    ordered = metrics_df.sort_values("rmse", ascending=True)
    plt.barh(ordered["model_name"], ordered["rmse"], color="#FF7900")
    plt.title("Forecasting Model Comparison (Rolling-Origin RMSE, Lower = Better)")
    plt.xlabel("RMSE (BRL)")
    p3 = FIGURES_DIR / "forecast_model_comparison.png"
    plt.tight_layout(); plt.savefig(p3, dpi=150); plt.close()
    saved.append(str(p3))

    recent = full_df.tail(60)
    plt.figure(figsize=(10, 4.5))
    plt.plot(recent["ds"], recent["y"], color="#38BDF8", label="Last 60 Active Days (Actual)")
    plt.plot(fc_90["forecast_date"], fc_90["predicted_revenue"], color="#FF7900", linewidth=2, label=f"90-Day Forecast ({best_model})")
    plt.fill_between(fc_90["forecast_date"], fc_90["lower_ci"], fc_90["upper_ci"], color="#FF7900", alpha=0.2, label="95% CI")
    plt.axvline(full_df["ds"].max(), color="#94A3B8", linestyle="--")
    plt.title(f"Post-Cutoff 30-Day & 90-Day Revenue Forecast (From {FORECAST_CUTOFF_DATE})")
    plt.ylabel("Revenue (BRL)")
    plt.legend(); plt.grid(True, alpha=0.25)
    p4 = FIGURES_DIR / "forecast_30d_90d.png"
    plt.tight_layout(); plt.savefig(p4, dpi=150); plt.close()
    saved.append(str(p4))

    return saved


def persist_forecasts_to_mysql(
    conn: Any,
    daily_metrics_df: pd.DataFrame,
    weekly_metrics_df: pd.DataFrame,
    cutoff_df: pd.DataFrame,
    wk_df: pd.DataFrame,
    fc_30: pd.DataFrame,
    fc_90: pd.DataFrame,
    fc_13w: pd.DataFrame,
    cat_fc: pd.DataFrame,
    best_daily: str,
    best_weekly: str,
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
        tr_end = (cutoff_df["ds"].max() - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
        te_start = (cutoff_df["ds"].max() - pd.Timedelta(days=29)).strftime("%Y-%m-%d")
        m_rows = [
            (
                r.model_name, "daily", float(r.mae), float(r.rmse),
                float(r.mape) if pd.notna(r.mape) else None, float(r.wape), float(r.smape),
                int(r.is_best),
                cutoff_df["ds"].min().strftime("%Y-%m-%d"), tr_end,
                te_start, cutoff_df["ds"].max().strftime("%Y-%m-%d"),
                MODEL_VERSION, now_str,
            )
            for r in daily_metrics_df.itertuples(index=False)
        ] + [
            (
                r.model_name, "weekly", float(r.mae), float(r.rmse),
                float(r.mape) if pd.notna(r.mape) else None, float(r.wape), float(r.smape),
                int(r.is_best),
                wk_df["ds"].min().strftime("%Y-%m-%d"),
                wk_df.iloc[-5]["ds"].strftime("%Y-%m-%d"),
                wk_df.iloc[-4]["ds"].strftime("%Y-%m-%d"),
                wk_df["ds"].max().strftime("%Y-%m-%d"),
                MODEL_VERSION, now_str,
            )
            for r in weekly_metrics_df.itertuples(index=False)
        ]
        cur.executemany(m_sql, m_rows)

        f_sql = """
        INSERT INTO ml_revenue_forecasts
            (granularity, horizon_label, forecast_date, model_name,
             predicted_revenue, lower_ci, upper_ci, model_version, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        fc_5w = fc_13w.iloc[:5]
        f_rows = [
            ("daily", "30d", r.forecast_date.strftime("%Y-%m-%d"), best_daily, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
            for r in fc_30.itertuples(index=False)
        ] + [
            ("daily", "90d", r.forecast_date.strftime("%Y-%m-%d"), best_daily, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
            for r in fc_90.itertuples(index=False)
        ] + [
            ("weekly", "30d", r.forecast_date.strftime("%Y-%m-%d"), best_weekly, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
            for r in fc_5w.itertuples(index=False)
        ] + [
            ("weekly", "90d", r.forecast_date.strftime("%Y-%m-%d"), best_weekly, float(r.predicted_revenue), float(r.lower_ci), float(r.upper_ci), MODEL_VERSION, now_str)
            for r in fc_13w.itertuples(index=False)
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

        # 1. Preserved Reference Evaluation on full 2018-08-01..2018-08-31 holdout
        ref_full_df = prepare_continuous_daily_series(raw_daily, USABLE_START_DATE, USABLE_END_DATE)
        ref_train, ref_test = chronological_split(ref_full_df, TEST_HORIZON_DAYS)
        ref_metrics_df, _ = evaluate_models_chronological(ref_train, ref_test)

        # 2. Cutoff Evaluation (excluding Aug 25-31 dataset wind-down cliff)
        cutoff_df = prepare_continuous_daily_series(raw_daily, USABLE_START_DATE, FORECAST_CUTOFF_DATE)
        ro_df = rolling_origin_validation(cutoff_df, n_folds=3, horizon=30)
        ro_summary = (
            ro_df.groupby("model_name")[["mae", "rmse", "wape", "smape"]]
            .mean()
            .round(2)
            .reset_index()
            .sort_values("rmse", ascending=True)
            .reset_index(drop=True)
        )
        ro_summary["mape"] = None
        ro_summary["is_best"] = 0
        ro_summary.loc[0, "is_best"] = 1
        best_model = str(ro_summary.iloc[0]["model_name"])

        _, cut_test = chronological_split(cutoff_df, 30)
        cut_train, _ = chronological_split(cutoff_df, 30)
        _, cut_preds = evaluate_models_chronological(cut_train, cut_test)

        fc_90 = forecast_with_model(cutoff_df, best_model, 90)
        fc_30 = fc_90.iloc[:30].copy()

        # 3. Weekly Forecasting
        wk_metrics, fc_13w, best_weekly, wk_df = evaluate_and_forecast_weekly(cutoff_df)

        # 4. Category-level 30-day forecasts
        cat_raw = load_category_daily_revenue(conn, top_n_categories=5)
        cat_fc_parts: List[pd.DataFrame] = []
        for cat_name, grp in cat_raw.groupby("product_category"):
            c_df = prepare_continuous_daily_series(grp[["ds", "y"]], USABLE_START_DATE, FORECAST_CUTOFF_DATE)
            c_fc = forecast_with_model(c_df, "SeasonalNaive_7D", 30)
            c_fc["product_category"] = cat_name
            c_fc["model_name"] = "SeasonalNaive_7D"
            cat_fc_parts.append(c_fc)
        cat_fc = pd.concat(cat_fc_parts, ignore_index=True) if cat_fc_parts else pd.DataFrame()

        charts = generate_forecast_charts(cutoff_df, cut_test, cut_preds, ro_summary, fc_90, best_model)
        joblib.dump(
            {
                "best_model": best_model,
                "best_weekly_model": best_weekly,
                "cutoff_window": (USABLE_START_DATE, FORECAST_CUTOFF_DATE),
                "last_train_values": cutoff_df.tail(30).to_dict(),
            },
            MODELS_DIR / "revenue_forecasting_best.joblib",
        )

        report = {
            "usable_window": {"start": USABLE_START_DATE, "end": FORECAST_CUTOFF_DATE, "days": len(cutoff_df)},
            "cutoff_justification": (
                "2018-08-01..2018-08-24 averaged R$ 40,160.79/day, whereas 2018-08-25..2018-08-31 dropped 88.2% "
                "to R$ 4,719.61/day due to dataset wind-down. Training cutoff set to 2018-08-22."
            ),
            "best_model": best_model,
            "best_weekly_model": best_weekly,
            "model_metrics": ro_summary.to_dict(orient="records"),
            "weekly_metrics": wk_metrics.to_dict(orient="records"),
            "reference_aug_full_holdout": ref_metrics_df.to_dict(orient="records"),
            "rolling_origin_summary": ro_summary.set_index("model_name")[["mae", "rmse", "wape", "smape"]].to_dict(orient="index"),
            "forecast_30d_total": round(float(fc_30["predicted_revenue"].sum()), 2),
            "forecast_90d_total": round(float(fc_90["predicted_revenue"].sum()), 2),
            "forecast_weekly_13w_total": round(float(fc_13w["predicted_revenue"].sum()), 2),
            "limitations": (
                "Olist spans 2016-09 to 2018-10 with sparse launch months in 2016 and an abrupt wind-down after 2018-08-24. "
                "Forecasts demonstrate historical post-cutoff continuation, not live market predictions."
            ),
            "charts": charts,
        }
        (METRICS_DIR / "revenue_forecasting_metrics.json").write_text(
            json.dumps(report, indent=2).replace(": NaN", ": null"), encoding="utf-8"
        )

        if persist:
            persist_forecasts_to_mysql(
                conn, ro_summary, wk_metrics, cutoff_df, wk_df, fc_30, fc_90, fc_13w, cat_fc, best_model, best_weekly
            )

        return report
    finally:
        if own_conn:
            conn.close()


if __name__ == "__main__":
    res = run_revenue_forecasting()
    print(f"Forecasting complete: best_daily={res['best_model']}, best_weekly={res['best_weekly_model']}, 30d={res['forecast_30d_total']}")
