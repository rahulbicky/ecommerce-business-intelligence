"""Tests for ml/customer_segmentation.py."""

from __future__ import annotations

import unittest
import numpy as np
import pandas as pd

from ml.customer_segmentation import (
    assign_cluster_profiles,
    build_preprocessing_pipeline,
    evaluate_k_range,
    prepare_rfm_features,
)


class TestCustomerSegmentation(unittest.TestCase):
    def setUp(self) -> None:
        rng = np.random.default_rng(42)
        self.df = pd.DataFrame(
            {
                "customer_unique_id": [f"U{i}" for i in range(60)] + ["U0"],  # includes duplicate
                "recency_days": np.concatenate([rng.integers(1, 30, 20), rng.integers(150, 300, 20), rng.integers(350, 500, 21)]),
                "frequency": np.concatenate([rng.integers(3, 6, 20), rng.integers(1, 2, 20), np.ones(21, dtype=int)]),
                "monetary": np.concatenate([rng.uniform(400, 1000, 20), rng.uniform(100, 250, 20), rng.uniform(20, 80, 21)]),
                "sql_rfm_segment": ["Champions"] * 20 + ["Recent Customers"] * 20 + ["At Risk"] * 21,
            }
        )

    def test_preprocessing_deduplicates_and_scales(self) -> None:
        clean = prepare_rfm_features(self.df)
        self.assertEqual(len(clean), 60)
        prep = build_preprocessing_pipeline()
        X = prep.fit_transform(clean[["recency_days", "frequency", "monetary"]].to_numpy(dtype=float))
        self.assertEqual(X.shape, (60, 3))
        self.assertAlmostEqual(float(X.mean()), 0.0, places=5)

    def test_k_evaluation_and_labeling(self) -> None:
        clean = prepare_rfm_features(self.df)
        X = build_preprocessing_pipeline().fit_transform(clean[["recency_days", "frequency", "monetary"]].to_numpy(dtype=float))
        eval_df = evaluate_k_range(X, k_min=2, k_max=4, random_state=42)
        self.assertEqual(list(eval_df["k"]), [2, 3, 4])
        self.assertTrue((eval_df["silhouette_score"] > 0).all())
        clean["cluster_id"] = [0] * 20 + [1] * 20 + [2] * 20
        labels, recs = assign_cluster_profiles(clean)
        self.assertEqual(set(labels.keys()), {0, 1, 2})
        self.assertEqual(set(recs.keys()), {0, 1, 2})


if __name__ == "__main__":
    unittest.main(verbosity=2)
