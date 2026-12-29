"""Tests for ml/market_basket.py and ml/recommendation_engine.py."""

from __future__ import annotations

import unittest
import pandas as pd

from ml.market_basket import build_transactions, mine_fpgrowth_rules
from ml.recommendation_engine import recommend_items


class TestMarketBasket(unittest.TestCase):
    def setUp(self) -> None:
        self.items_df = pd.DataFrame(
            [
                {"order_id": "O1", "order_item_id": 1, "product_id": "P1", "product_category": "BED_BATH_TABLE"},
                {"order_id": "O1", "order_item_id": 2, "product_id": "P2", "product_category": "HOME_COMFORT"},
                {"order_id": "O2", "order_item_id": 1, "product_id": "P1", "product_category": "BED_BATH_TABLE"},
                {"order_id": "O2", "order_item_id": 2, "product_id": "P2", "product_category": "HOME_COMFORT"},
                {"order_id": "O3", "order_item_id": 1, "product_id": "P1", "product_category": "BED_BATH_TABLE"},
                {"order_id": "O3", "order_item_id": 2, "product_id": "P2", "product_category": "HOME_COMFORT"},
                # Same product bought twice in 1 order (should NOT count as multi-distinct product)
                {"order_id": "O4", "order_item_id": 1, "product_id": "P3", "product_category": "ELECTRONICS"},
                {"order_id": "O4", "order_item_id": 2, "product_id": "P3", "product_category": "ELECTRONICS"},
            ]
        )
        self.pop_df = pd.DataFrame(
            [
                {"item": "BED_BATH_TABLE", "order_count": 3},
                {"item": "HOME_COMFORT", "order_count": 3},
                {"item": "ELECTRONICS", "order_count": 1},
            ]
        )

    def test_transactions_and_fpgrowth_rules(self) -> None:
        baskets, stats = build_transactions(self.items_df, "product_category")
        self.assertEqual(stats["total_orders"], 4)
        self.assertEqual(stats["multi_item_row_orders"], 4)
        self.assertEqual(stats["multi_distinct_product_category_orders"], 3)

        freq, rules = mine_fpgrowth_rules(baskets, min_support=0.2, min_confidence=0.5, min_lift=1.0, min_cooccurrence=2)
        self.assertFalse(freq.empty)
        self.assertFalse(rules.empty)
        self.assertTrue((rules["lift"] >= 1.0).all())

        recs = recommend_items("BED_BATH_TABLE", level="category", top_n=2, rules_df=rules, popularity_df=self.pop_df)
        self.assertEqual(recs[0]["recommended_item"], "HOME_COMFORT")
        self.assertEqual(recs[0]["score_type"], "association_rule")

    def test_popularity_fallback(self) -> None:
        recs = recommend_items("UNKNOWN_CAT", level="category", top_n=2, rules_df=pd.DataFrame(), popularity_df=self.pop_df)
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0]["score_type"], "popularity_fallback")


if __name__ == "__main__":
    unittest.main(verbosity=2)
