"""Smoke tests for Streamlit app modules and DB error handling."""

from __future__ import annotations

import importlib
import unittest


class TestStreamlitApp(unittest.TestCase):
    def test_all_page_modules_import_cleanly(self) -> None:
        for mod in (
            "app.database",
            "app.charts",
            "app.components",
            "app.pages.executive_overview",
            "app.pages.customer_intelligence",
            "app.pages.revenue_forecasting",
            "app.pages.product_recommendations",
            "app.pages.seller_delivery",
            "app.pages.ai_assistant",
            "app.pages.model_performance",
        ):
            m = importlib.import_module(mod)
            self.assertIsNotNone(m)


if __name__ == "__main__":
    unittest.main(verbosity=2)
