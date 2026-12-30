"""
backend/core/cache.py
---------------------
Thread-safe bounded TTL cache with filter-aware keys and explicit invalidation.
"""

from __future__ import annotations

import hashlib
import json
from threading import Lock
from typing import Any, Callable, TypeVar

from cachetools import TTLCache

from backend.core.config import get_settings

T = TypeVar("T")

_settings = get_settings()
_cache: TTLCache = TTLCache(
    maxsize=_settings.CACHE_MAX_SIZE,
    ttl=_settings.CACHE_TTL_SECONDS,
)
_lock = Lock()


def build_cache_key(prefix: str, **params: Any) -> str:
    """Create a deterministic cache key incorporating all active filter parameters."""
    serialized = json.dumps(params, sort_keys=True, default=str)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}:{digest}"


def cached_call(prefix: str, fn: Callable[[], T], **params: Any) -> T:
    """Return cached value if present; otherwise compute, store, and return."""
    key = build_cache_key(prefix, **params)
    with _lock:
        if key in _cache:
            return _cache[key]

    result = fn()
    with _lock:
        _cache[key] = result
    return result


def invalidate_cache() -> int:
    """Clear all cached analytics entries (e.g., after warehouse refresh)."""
    with _lock:
        count = len(_cache)
        _cache.clear()
        return count


def cache_stats() -> dict[str, int]:
    with _lock:
        return {
            "current_size": len(_cache),
            "max_size": _cache.maxsize,
            "ttl_seconds": int(_cache.ttl),
        }
