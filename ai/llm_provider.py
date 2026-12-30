"""
ai/llm_provider.py
------------------
Configurable LLM provider supporting Groq, optional local Ollama, and a clearly
labelled deterministic analytics fallback when no API key is configured.
Implements timeouts, bounded retries, and rate-limit handling.
"""

from __future__ import annotations

import os
import time
from typing import Optional

import requests
from dotenv import load_dotenv

from ai.config import PROJECT_ROOT


class LLMProviderError(RuntimeError):
    pass


class LLMClient:
    """Unified LLM wrapper with Groq, Ollama, and deterministic fallback modes."""

    def __init__(
        self,
        provider: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        groq_model: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
        ollama_model: Optional[str] = None,
        timeout_sec: int = 20,
        max_retries: int = 2,
    ) -> None:
        load_dotenv(PROJECT_ROOT / ".env")
        self.groq_api_key = groq_api_key if groq_api_key is not None else os.getenv("GROQ_API_KEY", "")
        self.groq_model = groq_model or os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        self.ollama_base_url = ollama_base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model = ollama_model or os.getenv("OLLAMA_MODEL", "llama3.2")
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries

        requested = (provider or os.getenv("LLM_PROVIDER", "groq")).strip().lower()
        if requested == "groq" and (not self.groq_api_key or self.groq_api_key == "your_groq_api_key_here"):
            self.mode = "deterministic"
        elif requested in ("groq", "ollama", "deterministic"):
            self.mode = requested
        else:
            self.mode = "deterministic"

    def is_live_llm(self) -> bool:
        return self.mode in ("groq", "ollama")

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        if self.mode == "deterministic":
            raise LLMProviderError("No live LLM configured (running in deterministic fallback mode).")

        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                if self.mode == "groq":
                    return self._call_groq(system_prompt, user_prompt)
                if self.mode == "ollama":
                    return self._call_ollama(system_prompt, user_prompt)
            except Exception as exc:
                last_err = exc
                err_str = str(exc).lower()
                if "model_not_found" in err_str or "does not exist" in err_str:
                    if self.mode == "groq" and self.groq_model != "openai/gpt-oss-20b":
                        self.groq_model = "openai/gpt-oss-20b"
                        continue
                    break
                if "429" in err_str or "rate limit" in err_str:
                    time.sleep(min(2 * (attempt + 1), 5))
                elif attempt < self.max_retries:
                    time.sleep(0.5)
        raise LLMProviderError(f"LLM provider '{self.mode}' failed after retries: {last_err}")

    def _call_groq(self, system_prompt: str, user_prompt: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_groq import ChatGroq

        llm = ChatGroq(
            api_key=self.groq_api_key,
            model=self.groq_model,
            temperature=0.0,
            timeout=self.timeout_sec,
            max_retries=0,
        )
        resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        return str(resp.content).strip()

    def _call_ollama(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self.ollama_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
        }
        r = requests.post(
            f"{self.ollama_base_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=self.timeout_sec,
        )
        r.raise_for_status()
        return str(r.json()["message"]["content"]).strip()
