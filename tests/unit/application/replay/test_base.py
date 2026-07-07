"""Tests for ReplayConfig, ReplayTick, ReplaySession.

Frozen dataclass invariants, fields, defaults.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from crypto_trader.application.replay.base import ReplayConfig, ReplaySession, ReplayTick


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def end() -> datetime:
    return datetime(2025, 3, 1, tzinfo=timezone.utc)


# ── ReplayConfig tests ──────────────────────────────────────────────


class TestReplayConfig:
    def test_frozen(self, start: datetime, end: datetime) -> None:
        c = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
        )
        with pytest.raises(AttributeError):
            c.speed = 5  # type: ignore[misc]

    def test_required_fields(self, start: datetime, end: datetime) -> None:
        c = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT", "ETH/USDT"),
            timeframe="1h",
            start_date=start,
            end_date=end,
        )
        assert c.exchange == "toobit"
        assert c.symbols == ("BTC/USDT", "ETH/USDT")
        assert c.timeframe == "1h"
        assert c.start_date == start
        assert c.end_date == end

    def test_defaults(self, start: datetime, end: datetime) -> None:
        c = ReplayConfig(
            exchange="binance",
            symbols=("BTC/USDT",),
            timeframe="5m",
            start_date=start,
            end_date=end,
        )
        assert c.speed == 1
        assert c.step_mode is False
        assert c.include_trades is False
        assert c.include_orderbook is False

    def test_custom_values(self, start: datetime, end: datetime) -> None:
        c = ReplayConfig(
            exchange="bybit",
            symbols=("ETH/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
            speed=10,
            step_mode=True,
            include_trades=True,
            include_orderbook=True,
        )
        assert c.speed == 10
        assert c.step_mode is True
        assert c.include_trades is True
        assert c.include_orderbook is True

    def test_symbols_tuple(self, start: datetime, end: datetime) -> None:
        c = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT", "ETH/USDT", "SOL/USDT"),
            timeframe="1h",
            start_date=start,
            end_date=end,
        )
        assert len(c.symbols) == 3
        assert isinstance(c.symbols, tuple)


# ── ReplayTick tests ────────────────────────────────────────────────


class TestReplayTick:
    def test_frozen(self, start: datetime) -> None:
        t = ReplayTick(timestamp=start, symbol="BTC/USDT", ohlcv=None)
        with pytest.raises(AttributeError):
            t.symbol = "ETH/USDT"  # type: ignore[misc]

    def test_required_fields(self, start: datetime) -> None:
        t = ReplayTick(timestamp=start, symbol="BTC/USDT", ohlcv=None)
        assert t.timestamp == start
        assert t.symbol == "BTC/USDT"
        assert t.ohlcv is None

    def test_defaults(self, start: datetime) -> None:
        t = ReplayTick(timestamp=start, symbol="ETH/USDT", ohlcv="some_candle")
        assert t.trades == ()
        assert t.orderbook is None
        assert t.tick_index == 0

    def test_custom_values(self, start: datetime) -> None:
        t = ReplayTick(
            timestamp=start,
            symbol="SOL/USDT",
            ohlcv="candle_data",
            trades=("trade1", "trade2"),
            orderbook="book_data",
            tick_index=42,
        )
        assert t.ohlcv == "candle_data"
        assert t.trades == ("trade1", "trade2")
        assert t.orderbook == "book_data"
        assert t.tick_index == 42


# ── ReplaySession tests ─────────────────────────────────────────────


class TestReplaySession:
    def test_frozen(self, start: datetime, end: datetime) -> None:
        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
        )
        s = ReplaySession(session_id="abc123", config=config)
        with pytest.raises(AttributeError):
            s.status = "running"  # type: ignore[misc]

    def test_required_fields(self, start: datetime, end: datetime) -> None:
        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
        )
        s = ReplaySession(session_id="test-session-1", config=config)
        assert s.session_id == "test-session-1"
        assert s.config == config

    def test_defaults(self, start: datetime, end: datetime) -> None:
        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
        )
        s = ReplaySession(session_id="s1", config=config)
        assert s.current_index == 0
        assert s.total_ticks == 0
        assert s.status == "created"
        assert isinstance(s.started_at, datetime)

    def test_custom_values(self, start: datetime, end: datetime) -> None:
        custom_start = datetime(2025, 2, 1, tzinfo=timezone.utc)
        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="5m",
            start_date=start,
            end_date=end,
        )
        s = ReplaySession(
            session_id="s2",
            config=config,
            started_at=custom_start,
            current_index=10,
            total_ticks=100,
            status="paused",
        )
        assert s.started_at == custom_start
        assert s.current_index == 10
        assert s.total_ticks == 100
        assert s.status == "paused"

    def test_status_values(self, start: datetime, end: datetime) -> None:
        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
        )
        for status in ("created", "running", "paused", "completed", "error"):
            s = ReplaySession(session_id=status, config=config, status=status)
            assert s.status == status
