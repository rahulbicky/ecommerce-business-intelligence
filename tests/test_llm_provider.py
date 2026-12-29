"""Tests for ai/llm_provider.py — fallback, failure, and mocked live provider."""

from __future__ import annotations

import unittest
from unittest.mock import patch
from ai.llm_provider import LLMClient, LLMProviderError


class TestLLMProvider(unittest.TestCase):
    def test_missing_api_key_falls_back_to_deterministic(self) -> None:
        client = LLMClient(provider="groq", groq_api_key="")
        self.assertEqual(client.mode, "deterministic")
        self.assertFalse(client.is_live_llm())
        with self.assertRaises(LLMProviderError):
            client.invoke("sys", "usr")

    def test_mocked_groq_success_and_retry_failure(self) -> None:
        client = LLMClient(provider="groq", groq_api_key="fake-key", max_retries=1)
        self.assertEqual(client.mode, "groq")
        with patch.object(client, "_call_groq", return_value="SELECT 1"):
            self.assertEqual(client.invoke("s", "u"), "SELECT 1")

        with patch.object(client, "_call_groq", side_effect=RuntimeError("429 rate limit")):
            with self.assertRaises(LLMProviderError):
                client.invoke("s", "u")


if __name__ == "__main__":
    unittest.main(verbosity=2)
