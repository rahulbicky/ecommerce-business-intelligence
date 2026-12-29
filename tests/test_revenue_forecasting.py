"""Tests for ml/revenue_forecasting.py."""

from __future__ import annotations

import unittest
import numpy as np
import pandas as pd

from ml.evaluation import compute_forecast_metrics
from ml.revenue_forecasting import (
    chronological_split,
    evaluate_models_chronological,
    prepare_continuous_daily_series,
)


class TestRevenueForecasting(unittest.TestCase):
    def setUp(self) -> None:
        dates = pd.date_range("2018-01-01", "2018-04-30", freq="D")
        # Weekly seasonal synthetic signal with gap removed to test reindexing
        vals = 1000.0 + 200.0 * np.sin(2 * np.pi * np.arange(len(dates)) / 7.0)
        self.raw = pd.DataFrame({"ds": dates, "orders": 10, "y": vals}).drop(index=[5, 10])

    def test_continuous_series_and_chronological_split(self) -> None:
        cont = prepare_continuous_daily_series(self.raw, "2018-01-01", "2018-04-30")
        self.assertEqual(len(cont), 120)
        train, test = chronological_split(cont, test_days=20)
        self.assertEqual(len(train), 100)
        self.assertEqual(len(test), 20)
        # Ensure strict chronological ordering (no leakage)
        self.assertLess(train["ds"].max(), test["ds"].min())

    def test_metrics_and_model_comparison(self) -> None:
        cont = prepare_continuous_daily_series(self.raw, "2018-01-01", "2018-04-30")
        train, test = chronological_split(cont, test_days=20)
        metrics_df, preds = evaluate_models_chronological(train, test)
        self.assertIn("SeasonalNaive_7D", preds)
        self.assertEqual(int(metrics_df["is_best"].sum()), 1)
        m_zero = compute_forecast_metrics(np.array([0.0, 10.0]), np.array([1.0, 9.0]))
        self.assertIsNone(m_zero["mape"])
        self.assertGreater(m_zero["wape"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
