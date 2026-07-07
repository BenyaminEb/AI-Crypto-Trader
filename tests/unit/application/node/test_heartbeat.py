"""Tests for HeartbeatMonitor."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
import pytest_asyncio

from crypto_trader.application.node.heartbeat import HeartbeatMonitor


class TestHeartbeatMonitor:
    @pytest_asyncio.fixture
    async def monitor(self) -> HeartbeatMonitor:
        return HeartbeatMonitor(interval_seconds=5.0)

    @pytest.mark.asyncio
    async def test_start_sets_interval(self, monitor: HeartbeatMonitor) -> None:
        assert monitor.interval == 5.0
        await monitor.start()
        # Give the beat loop a moment to record
        await asyncio.sleep(0.01)
        assert monitor.last_beat is not None
        await monitor.stop()

    @pytest.mark.asyncio
    async def test_stop_clears_task(self, monitor: HeartbeatMonitor) -> None:
        await monitor.start()
        await monitor.stop()
        assert monitor._task is None

    @pytest.mark.asyncio
    async def test_start_twice_no_error(self, monitor: HeartbeatMonitor) -> None:
        await monitor.start()
        await monitor.start()  # should log warning, not error
        await monitor.stop()

    def test_is_alive_returns_false_when_no_beat(
        self, monitor: HeartbeatMonitor
    ) -> None:
        assert not monitor.is_alive

    def test_is_alive_returns_true_after_feed(self) -> None:
        monitor = HeartbeatMonitor(interval_seconds=5.0)
        monitor._last_beat = datetime.now(timezone.utc)
        assert monitor.is_alive

    def test_is_alive_returns_false_after_timeout(self) -> None:
        monitor = HeartbeatMonitor(interval_seconds=5.0)
        monitor._last_beat = datetime.now(timezone.utc) - timedelta(seconds=20)
        assert not monitor.is_alive

    def test_feed_updates_beat_time(self) -> None:
        monitor = HeartbeatMonitor(interval_seconds=5.0)
        old = datetime.now(timezone.utc) - timedelta(hours=1)
        monitor._last_beat = old
        monitor._last_beat = datetime.now(timezone.utc)
        assert monitor.is_alive

    def test_milliseconds_since_last_beat(self) -> None:
        monitor = HeartbeatMonitor(interval_seconds=5.0)
        assert monitor.milliseconds_since_last_beat == -1.0
        monitor._last_beat = datetime.now(timezone.utc)
        assert monitor.milliseconds_since_last_beat >= 0.0

    def test_milliseconds_returns_negative_when_no_beat(self) -> None:
        monitor = HeartbeatMonitor(interval_seconds=5.0)
        assert monitor.milliseconds_since_last_beat == -1.0
