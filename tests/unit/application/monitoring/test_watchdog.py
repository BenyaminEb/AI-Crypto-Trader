"""Tests for Watchdog."""
from __future__ import annotations

import time
from unittest.mock import patch

import pytest
import pytest_asyncio

from crypto_trader.application.monitoring.watchdog import Watchdog


class TestWatchdog:
    @pytest.mark.asyncio
    async def test_feed_resets_timer(self) -> None:
        wd = Watchdog(timeout_seconds=30.0)
        await wd.start()
        wd.feed()
        assert not wd.is_expired
        assert wd.time_remaining > 0.0
        await wd.stop()

    @pytest.mark.asyncio
    async def test_start_sets_running(self) -> None:
        wd = Watchdog(timeout_seconds=30.0)
        await wd.start()
        assert wd.time_remaining > 0.0
        await wd.stop()

    @pytest.mark.asyncio
    async def test_stop_clears(self) -> None:
        wd = Watchdog(timeout_seconds=30.0)
        await wd.start()
        await wd.stop()
        # After stop, expired returns False and time_remaining returns timeout
        assert not wd.is_expired

    def test_is_expired_after_timeout(self) -> None:
        wd = Watchdog(timeout_seconds=0.01)  # 10ms timeout
        wd._running = True
        wd._last_feed = time.monotonic() - 1.0  # 1 second ago
        assert wd.is_expired

    def test_not_expired_within_timeout(self) -> None:
        wd = Watchdog(timeout_seconds=30.0)
        wd._running = True
        wd._last_feed = time.monotonic()
        assert not wd.is_expired

    def test_time_remaining_positive_before_expiry(self) -> None:
        wd = Watchdog(timeout_seconds=30.0)
        wd._running = True
        wd._last_feed = time.monotonic()
        remaining = wd.time_remaining
        assert 25.0 <= remaining <= 30.0

    def test_time_remaining_zero_after_expiry(self) -> None:
        wd = Watchdog(timeout_seconds=0.01)
        wd._running = True
        wd._last_feed = time.monotonic() - 1.0
        assert wd.time_remaining == 0.0

    def test_repr(self) -> None:
        wd = Watchdog(timeout_seconds=30.0)
        assert "Watchdog" in repr(wd)
        assert "30" in repr(wd)
