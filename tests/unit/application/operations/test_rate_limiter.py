"""Tests for RateLimiter."""
from __future__ import annotations

import pytest
import pytest_asyncio

from crypto_trader.application.operations.rate_limiter import RateLimiter


class TestRateLimiter:
    @pytest.mark.asyncio
    async def test_acquire_returns_true_within_limit(self) -> None:
        rl = RateLimiter(max_calls=3, window_seconds=10.0)
        assert await rl.acquire("key1")
        assert await rl.acquire("key1")
        assert await rl.acquire("key1")

    @pytest.mark.asyncio
    async def test_acquire_returns_false_when_exceeded(self) -> None:
        rl = RateLimiter(max_calls=2, window_seconds=10.0)
        assert await rl.acquire("key1")
        assert await rl.acquire("key1")
        assert not await rl.acquire("key1")

    @pytest.mark.asyncio
    async def test_context_manager(self) -> None:
        rl = RateLimiter(max_calls=5, window_seconds=10.0)
        async with rl as limiter:
            assert limiter is rl
            assert await limiter.acquire("test")

    @pytest.mark.asyncio
    async def test_remaining_count(self) -> None:
        rl = RateLimiter(max_calls=5, window_seconds=10.0)
        # Note: remaining is a @property that always uses "default" key
        assert rl.remaining == 5
        await rl.acquire("test")
        # Acquire with "test" key doesn't affect "default" key
        assert rl.remaining == 5
        await rl.acquire()
        assert rl.remaining == 4

    @pytest.mark.asyncio
    async def test_key_isolation(self) -> None:
        rl = RateLimiter(max_calls=2, window_seconds=10.0)
        assert await rl.acquire("key-a")
        assert await rl.acquire("key-a")
        assert not await rl.acquire("key-a")
        # Different key still works
        assert await rl.acquire("key-b")
        assert await rl.acquire("key-b")
        assert not await rl.acquire("key-b")

    @pytest.mark.asyncio
    async def test_default_key(self) -> None:
        rl = RateLimiter(max_calls=1, window_seconds=10.0)
        assert await rl.acquire()
        assert not await rl.acquire()
