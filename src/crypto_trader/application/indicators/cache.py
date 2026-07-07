"""Optional indicator result cache.

In-memory LRU cache keyed by (indicator, exchange, symbol, timeframe).
TTL-based expiry.
"""
from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any

from crypto_trader.application.indicators.base import (
    IndicatorContext,
    IndicatorResult,
)


class IndicatorCache:
    """In-memory LRU cache for indicator results.

    Thread-safe for async use. No external dependencies.
    """

    def __init__(self, maxsize: int = 1000, default_ttl_ms: int = 5000) -> None:
        self._maxsize = maxsize
        self._default_ttl_ms = default_ttl_ms
        self._store: OrderedDict[str, tuple[float, IndicatorResult]] = OrderedDict()

    def _make_key(
        self,
        indicator: str,
        ctx: IndicatorContext,
        params: tuple[Any, ...] = (),
    ) -> str:
        return f"{indicator}:{ctx.exchange}:{ctx.symbol}:{ctx.timeframe}:{params}"

    def get(
        self,
        indicator: str,
        ctx: IndicatorContext,
        params: tuple[Any, ...] = (),
    ) -> IndicatorResult | None:
        """Return cached result if fresh, else None."""
        key = self._make_key(indicator, ctx, params)
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, result = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return result

    def set(
        self,
        indicator: str,
        ctx: IndicatorContext,
        result: IndicatorResult,
        params: tuple[Any, ...] = (),
        ttl_ms: int | None = None,
    ) -> None:
        """Cache an indicator result."""
        key = self._make_key(indicator, ctx, params)
        ttl = (ttl_ms if ttl_ms is not None else self._default_ttl_ms) / 1000.0
        expires_at = time.monotonic() + ttl
        self._store[key] = (expires_at, result)
        self._store.move_to_end(key)
        self._evict()

    def invalidate(
        self,
        indicator: str | None = None,
        exchange: str | None = None,
        symbol: str | None = None,
    ) -> int:
        """Invalidate matching cache entries. Returns count removed."""
        before = len(self._store)
        if indicator is None and exchange is None and symbol is None:
            self._store.clear()
            return before
        keys_to_remove = []
        for key in self._store:
            parts = key.split(":")
            if indicator and parts[0] != indicator.lower():
                continue
            if exchange and parts[1] != exchange:
                continue
            if symbol and parts[2] != symbol:
                continue
            keys_to_remove.append(key)
        for k in keys_to_remove:
            self._store.pop(k, None)
        return before - len(self._store)

    def clear(self) -> None:
        """Clear all cached results."""
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)

    def _evict(self) -> None:
        while len(self._store) > self._maxsize:
            self._store.popitem(last=False)
