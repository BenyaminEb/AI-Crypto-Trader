"""Rate limiter — token-bucket style async rate limiting.

Limits calls per key within a sliding time window.
"""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict


class RateLimiter:
    """Async rate limiter using a token-bucket-like approach.

    Args:
        max_calls: Max calls allowed within the window.
        window_seconds: Time window for rate limiting (seconds).
    """

    def __init__(
        self, max_calls: int = 10, window_seconds: float = 1.0
    ) -> None:
        self._max_calls = max_calls
        self._window = window_seconds
        self._buckets: dict[str, list[float]] = defaultdict(list)

    async def acquire(self, key: str = "default") -> bool:
        """Try to acquire a slot. Returns True if allowed."""
        now = time.monotonic()
        cutoff = now - self._window
        bucket = self._buckets[key]

        # Purge expired entries
        self._buckets[key] = [t for t in bucket if t > cutoff]

        if len(self._buckets[key]) >= self._max_calls:
            return False

        self._buckets[key].append(now)
        return True

    @property
    def remaining(self, key: str = "default") -> int:
        """How many calls remain in the current window."""
        now = time.monotonic()
        cutoff = now - self._window
        bucket = [t for t in self._buckets.get(key, []) if t > cutoff]
        return max(0, self._max_calls - len(bucket))

    async def __aenter__(self) -> "RateLimiter":
        return self

    async def __aexit__(self, *args: object) -> None:
        pass
