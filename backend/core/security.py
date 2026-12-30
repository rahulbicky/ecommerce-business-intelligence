"""
backend/core/security.py
------------------------
HTTP security middleware (request body size limit) and in-memory sliding-window
rate limiter for expensive endpoints such as /api/v1/ai/query.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.config import get_settings
from backend.core.exceptions import RateLimitExceededError


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject oversized HTTP request bodies before parsing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        max_bytes = get_settings().MAX_REQUEST_BODY_BYTES
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": f"Request body exceeds {max_bytes} bytes limit."},
                    )
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})
        return await call_next(request)


class SlidingWindowRateLimiter:
    """Thread-safe per-client sliding-window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._hits[client_key]
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                raise RateLimitExceededError(
                    f"Rate limit exceeded ({self.max_requests} requests per {self.window_seconds}s)."
                )
            dq.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


ai_rate_limiter = SlidingWindowRateLimiter(
    max_requests=get_settings().AI_RATE_LIMIT_PER_MINUTE,
    window_seconds=60,
)
