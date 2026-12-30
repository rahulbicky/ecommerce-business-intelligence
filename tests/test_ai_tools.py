"""Tests for ai/tools.py — read-only MySQL account permissions & ML retrieval."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from dotenv import load_dotenv

from ai.config import get_readonly_mysql_connection
from ai.tools import execute_readonly_sql, fetch_ml_results

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
HAS_RO_CREDS = bool(os.getenv("DB_READONLY_USER") and os.getenv("DB_READONLY_PASSWORD"))


@unittest.skipUnless(HAS_RO_CREDS, "Requires DB_READONLY_USER and DB_READONLY_PASSWORD in .env")
class TestAIToolsReadOnlyMySQL(unittest.TestCase):
    def test_readonly_user_can_select_approved_views_and_cannot_write(self) -> None:
        ok, rows, _, _, _, err = execute_readonly_sql(
            "SELECT ROUND(SUM(total_payment_value), 2) AS rev FROM fact_orders WHERE is_valid_order = 1"
        )
        self.assertTrue(ok, err)
        self.assertEqual(rows[0]["rev"], 15739137.01)

        # Direct MySQL permission check: readonly user cannot INSERT or query unapproved etl_load_log
        conn = get_readonly_mysql_connection()
        cur = conn.cursor()
        try:
            with self.assertRaises(Exception):
                cur.execute("SELECT * FROM etl_load_log LIMIT 1")
            with self.assertRaises(Exception):
                cur.execute("DELETE FROM ml_forecast_metrics")
        finally:
            cur.close()
            conn.close()

    def test_fetch_ml_results(self) -> None:
        res = fetch_ml_results(topic="all")
        self.assertEqual(len(res["segmentation"]), 3)
        self.assertGreaterEqual(len(res["forecast_metrics"]), 5)
        self.assertEqual(len(res["forecast_30d"]), 30)
        self.assertGreaterEqual(len(res["association_rules"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
