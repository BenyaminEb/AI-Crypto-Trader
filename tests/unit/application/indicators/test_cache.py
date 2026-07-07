"""Tests for IndicatorCache."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.indicators.base import (
    IndicatorContext,
    IndicatorResult,
)
from crypto_trader.application.indicators.cache import IndicatorCache


# ── helpers ──────────────────────────────────────────────────────


def make_ctx(
    exchange: str = "toobit",
    symbol: str = "BTC/USDT",
    timeframe: str = "1m",
) -> IndicatorContext:
    return IndicatorContext(
        exchange=exchange,
        symbol=symbol,
        timeframe=timeframe,
    )


def make_result(indicator: str = "sma") -> IndicatorResult:
    return IndicatorResult(
        indicator=indicator,
        exchange="toobit",
        symbol="BTC/USDT",
        timeframe="1m",
        values=(Decimal("100"),),
    )


# ── IndicatorCache ───────────────────────────────────────────────


class TestIndicatorCache:
    def test_get_miss(self) -> None:
        cache = IndicatorCache()
        ctx = make_ctx()
        assert cache.get("sma", ctx) is None

    def test_set_and_get(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        result = make_result()
        cache.set("sma", ctx, result)
        cached = cache.get("sma", ctx)
        assert cached is not None
        assert cached.indicator == "sma"
        assert cached.values == (Decimal("100"),)

    def test_get_returns_same_object(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        result = make_result()
        cache.set("sma", ctx, result)
        cached = cache.get("sma", ctx)
        assert cached is result

    def test_cache_key_includes_exchange(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(exchange="toobit")
        ctx2 = make_ctx(exchange="binance")
        cache.set("sma", ctx1, make_result())
        assert cache.get("sma", ctx1) is not None
        assert cache.get("sma", ctx2) is None

    def test_cache_key_includes_symbol(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(symbol="BTC/USDT")
        ctx2 = make_ctx(symbol="ETH/USDT")
        cache.set("sma", ctx1, make_result())
        assert cache.get("sma", ctx1) is not None
        assert cache.get("sma", ctx2) is None

    def test_cache_key_includes_timeframe(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(timeframe="1m")
        ctx2 = make_ctx(timeframe="5m")
        cache.set("sma", ctx1, make_result())
        assert cache.get("sma", ctx1) is not None
        assert cache.get("sma", ctx2) is None

    def test_cache_key_includes_indicator_name(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result("sma"))
        cache.set("ema", ctx, make_result("ema"))
        assert cache.get("sma", ctx) is not None
        assert cache.get("ema", ctx) is not None
        sma_result = cache.get("sma", ctx)
        assert sma_result is not None
        assert sma_result.indicator == "sma"

    def test_cache_key_includes_params(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result(), params=(14,))
        assert cache.get("sma", ctx) is None
        assert cache.get("sma", ctx, params=(14,)) is not None

    @pytest.mark.asyncio
    async def test_ttl_expiry(self) -> None:
        cache = IndicatorCache(default_ttl_ms=50)  # 50ms TTL
        ctx = make_ctx()
        cache.set("sma", ctx, make_result())
        assert cache.get("sma", ctx) is not None
        await asyncio.sleep(0.06)
        assert cache.get("sma", ctx) is None

    @pytest.mark.asyncio
    async def test_ttl_per_entry(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result(), ttl_ms=50)
        assert cache.get("sma", ctx) is not None
        await asyncio.sleep(0.06)
        assert cache.get("sma", ctx) is None

    def test_invalidate_all(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(exchange="toobit", symbol="BTC/USDT")
        ctx2 = make_ctx(exchange="binance", symbol="ETH/USDT")
        cache.set("sma", ctx1, make_result())
        cache.set("ema", ctx2, make_result())
        assert cache.size == 2
        cache.invalidate()  # no args = clear all
        assert cache.size == 0

    def test_invalidate_by_indicator(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result("sma"))
        cache.set("ema", ctx, make_result("ema"))
        removed = cache.invalidate(indicator="sma")
        assert removed == 1
        assert cache.get("sma", ctx) is None
        assert cache.get("ema", ctx) is not None

    def test_invalidate_by_exchange(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(exchange="toobit")
        ctx2 = make_ctx(exchange="binance")
        cache.set("sma", ctx1, make_result())
        cache.set("sma", ctx2, make_result())
        removed = cache.invalidate(exchange="toobit")
        assert removed == 1
        assert cache.get("sma", ctx1) is None
        assert cache.get("sma", ctx2) is not None

    def test_invalidate_by_symbol(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(symbol="BTC/USDT")
        ctx2 = make_ctx(symbol="ETH/USDT")
        cache.set("sma", ctx1, make_result())
        cache.set("sma", ctx2, make_result())
        removed = cache.invalidate(symbol="BTC/USDT")
        assert removed == 1
        assert cache.get("sma", ctx1) is None
        assert cache.get("sma", ctx2) is not None

    def test_invalidate_combined(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx1 = make_ctx(exchange="toobit", symbol="BTC/USDT")
        ctx2 = make_ctx(exchange="toobit", symbol="ETH/USDT")
        cache.set("sma", ctx1, make_result())
        cache.set("sma", ctx2, make_result())
        removed = cache.invalidate(exchange="toobit", symbol="BTC/USDT")
        assert removed == 1
        assert cache.get("sma", ctx1) is None
        assert cache.get("sma", ctx2) is not None

    def test_invalidate_nonexistent(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        removed = cache.invalidate(indicator="nonexistent")
        assert removed == 0

    def test_clear(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result())
        cache.set("ema", ctx, make_result("ema"))
        assert cache.size == 2
        cache.clear()
        assert cache.size == 0

    def test_eviction_lru(self) -> None:
        cache = IndicatorCache(maxsize=3, default_ttl_ms=60000)
        ctx = make_ctx()
        results = [make_result(f"ind{i}") for i in range(4)]
        for i, r in enumerate(results):
            cache.set(f"ind{i}", ctx, r)
        # ind0 should be evicted (LRU), ind1-3 remain
        assert cache.get("ind0", ctx) is None
        assert cache.get("ind1", ctx) is not None
        assert cache.get("ind2", ctx) is not None
        assert cache.get("ind3", ctx) is not None
        assert cache.size == 3

    def test_eviction_lru_order(self) -> None:
        """Eviction order: oldest entries evicted first (FIFO, no promotion on get)."""
        cache = IndicatorCache(maxsize=3, default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("ind0", ctx, make_result("ind0"))
        cache.set("ind1", ctx, make_result("ind1"))
        cache.set("ind2", ctx, make_result("ind2"))
        # Add one more — ind0 gets evicted (oldest)
        cache.set("ind3", ctx, make_result("ind3"))
        assert cache.get("ind0", ctx) is None  # evicted
        assert cache.get("ind1", ctx) is not None
        assert cache.get("ind2", ctx) is not None
        assert cache.get("ind3", ctx) is not None
        assert cache.size == 3

    def test_expired_entry_evicted_on_get(self) -> None:
        """Expired entry is removed from store on access."""
        cache = IndicatorCache(default_ttl_ms=0)  # instantly expires
        ctx = make_ctx()
        cache.set("sma", ctx, make_result())
        assert cache.get("sma", ctx) is None
        assert cache.size == 0

    def test_size_property(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        assert cache.size == 0
        ctx = make_ctx()
        cache.set("sma", ctx, make_result())
        assert cache.size == 1

    def test_set_overwrites_existing(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        r1 = make_result("sma")
        r2 = make_result("sma")
        cache.set("sma", ctx, r1)
        cache.set("sma", ctx, r2)
        cached = cache.get("sma", ctx)
        assert cached is r2

    def test_invalidate_only_indicator_matches(self) -> None:
        """Invalidate by indicator should not clear other cached entries with same exchange/symbol."""
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result("sma"))
        cache.set("ema", ctx, make_result("ema"))
        cache.invalidate(indicator="sma")
        assert cache.get("ema", ctx) is not None

    def test_zero_ttl(self) -> None:
        """Explicit ttl_ms=0 means cache is effectively disabled."""
        cache = IndicatorCache(default_ttl_ms=60000)
        ctx = make_ctx()
        cache.set("sma", ctx, make_result(), ttl_ms=0)
        assert cache.get("sma", ctx) is None
