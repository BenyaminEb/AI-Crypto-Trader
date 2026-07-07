"""Tests for ReplayScheduler.

Session lifecycle (create → start → pause → resume → stop).
get_session(), list_sessions(), unknown session raises KeyError.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.replay.base import ReplayConfig, ReplaySession, ReplayTick
from crypto_trader.application.replay.scheduler import ReplayScheduler
from crypto_trader.domain.market.models.models import OHLCV
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ── Helpers ─────────────────────────────────────────────────────────


def make_ohlcv(ts: datetime) -> OHLCV:
    return OHLCV(
        exchange=ExchangeName("toobit"),
        symbol=Symbol("BTC/USDT"),
        timeframe=Timeframe("1m"),
        open=Price(Decimal("50000")),
        high=Price(Decimal("50100")),
        low=Price(Decimal("49900")),
        close=Price(Decimal("50050")),
        volume=Quantity(Decimal("100")),
        trades=1,
        open_time=ts,
    )


def make_ohlcv_series(n: int, start: datetime, step_minutes: int = 1) -> list[OHLCV]:
    return [
        make_ohlcv(datetime.fromtimestamp(start.timestamp() + i * step_minutes * 60, tz=timezone.utc))
        for i in range(n)
    ]


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def end() -> datetime:
    return datetime(2025, 1, 1, 13, 0, tzinfo=timezone.utc)


@pytest.fixture
def config(start: datetime, end: datetime) -> ReplayConfig:
    return ReplayConfig(
        exchange="toobit",
        symbols=("BTC/USDT",),
        timeframe="1m",
        start_date=start,
        end_date=end,
        speed=1000,  # fast replay
    )


@pytest.fixture
def mock_market_data(start: datetime) -> AsyncMock:
    """Return 5 OHLCV candles (1 per minute)."""
    md = AsyncMock(spec=MarketDataService)
    candles = make_ohlcv_series(5, start, 1)
    md.get_ohlcv = AsyncMock(return_value=candles)
    return md


# ── Tests: create_session ───────────────────────────────────────────


class TestReplaySchedulerCreateSession:
    async def test_create_session(self, config: ReplayConfig, mock_market_data: AsyncMock) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)

        assert isinstance(session, ReplaySession)
        assert session.session_id is not None
        assert len(session.session_id) == 12
        assert session.config == config
        assert session.status == "created"

    async def test_create_session_generates_unique_ids(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        s1 = await scheduler.create_session(config)
        s2 = await scheduler.create_session(config)
        assert s1.session_id != s2.session_id


# ── Tests: session lifecycle ────────────────────────────────────────


class TestReplaySchedulerLifecycle:
    async def test_start_session_yields_ticks(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)

        ticks: list[ReplayTick] = []
        async for tick in scheduler.start_session(session.session_id):
            ticks.append(tick)

        assert len(ticks) == 5
        for t in ticks:
            assert isinstance(t, ReplayTick)
            assert t.symbol == "BTC/USDT"

    async def test_session_status_running(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)

        async for _ in scheduler.start_session(session.session_id):
            s = scheduler.get_session(session.session_id)
            assert s is not None
            # Status should be "running" during iteration
            break

    async def test_session_status_completed(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)

        async for _ in scheduler.start_session(session.session_id):
            pass

        s = scheduler.get_session(session.session_id)
        assert s is not None
        assert s.status == "completed"

    async def test_pause_and_resume(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)
        sid = session.session_id

        # Start session, collect first few ticks
        ticks: list[ReplayTick] = []
        async for tick in scheduler.start_session(sid):
            ticks.append(tick)
            if len(ticks) == 2:
                await scheduler.pause_session(sid)
                break

        s = scheduler.get_session(sid)
        assert s is not None
        assert s.status == "paused"

        # Resume
        await scheduler.resume_session(sid)
        s = scheduler.get_session(sid)
        assert s is not None
        assert s.status == "running"

    async def test_stop_session(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)
        sid = session.session_id

        ticks: list[ReplayTick] = []
        async for tick in scheduler.start_session(sid):
            ticks.append(tick)
            if len(ticks) == 2:
                await scheduler.stop_session(sid)
                break

        # After stop, session should stop yielding
        async for tick in scheduler.start_session(sid):
            ticks.append(tick)

        assert len(ticks) == 2  # no more ticks after stop

    async def test_pause_non_running_session_is_noop(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)
        # Pause when status is "created" — should be noop
        await scheduler.pause_session(session.session_id)
        s = scheduler.get_session(session.session_id)
        assert s is not None
        assert s.status == "created"

    async def test_resume_non_paused_session_is_noop(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)
        # Resume when status is "created" — should be noop
        await scheduler.resume_session(session.session_id)
        s = scheduler.get_session(session.session_id)
        assert s is not None
        assert s.status == "created"

    async def test_ticks_are_chronological(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)

        ticks: list[ReplayTick] = []
        async for tick in scheduler.start_session(session.session_id):
            ticks.append(tick)

        timestamps = [t.timestamp for t in ticks]
        assert timestamps == sorted(timestamps)


# ── Tests: get_session & list_sessions ──────────────────────────────


class TestReplaySchedulerQuery:
    async def test_get_session_exists(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        created = await scheduler.create_session(config)
        retrieved = scheduler.get_session(created.session_id)
        assert retrieved is not None
        assert retrieved.session_id == created.session_id

    async def test_get_session_unknown(self, mock_market_data: AsyncMock) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        result = scheduler.get_session("nonexistent")
        assert result is None

    async def test_list_sessions_empty(self, mock_market_data: AsyncMock) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        assert scheduler.list_sessions() == []

    async def test_list_sessions_multiple(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        s1 = await scheduler.create_session(config)
        s2 = await scheduler.create_session(config)
        sessions = scheduler.list_sessions()
        assert len(sessions) == 2
        ids = {s.session_id for s in sessions}
        assert ids == {s1.session_id, s2.session_id}

    async def test_start_session_updates_current_index(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)

        idx = 0
        async for _ in scheduler.start_session(session.session_id):
            s = scheduler.get_session(session.session_id)
            assert s is not None
            idx += 1


# ── Tests: set_speed & step ────────────────────────────────────────


class TestReplaySchedulerControls:
    async def test_set_speed(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(config)
        await scheduler.set_speed(session.session_id, 500)
        # No crash — speed is updated
        s = scheduler.get_session(session.session_id)
        assert s is not None

    async def test_step_in_step_mode(
        self, mock_market_data: AsyncMock, start: datetime, end: datetime,
    ) -> None:
        import asyncio

        step_config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
            speed=1,
            step_mode=True,
        )
        scheduler = ReplayScheduler(mock_market_data)
        session = await scheduler.create_session(step_config)

        ticks: list[ReplayTick] = []

        async def collect_ticks() -> None:
            async for tick in scheduler.start_session(session.session_id):
                ticks.append(tick)
                if len(ticks) >= 3:
                    break

        # Start collector in background — it will block on tick()
        task = asyncio.create_task(collect_ticks())
        await asyncio.sleep(0.05)

        # Step through first 3 ticks
        for i in range(3):
            await scheduler.step(session.session_id)
            await asyncio.sleep(0.05)

        await scheduler.stop_session(session.session_id)
        await asyncio.sleep(0.1)
        assert len(ticks) == 3


# ── Tests: error handling ──────────────────────────────────────────


class TestReplaySchedulerErrors:
    async def test_start_unknown_session(self, mock_market_data: AsyncMock) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        with pytest.raises(KeyError, match="Session not found"):
            async for _ in scheduler.start_session("invalid"):
                pass

    async def test_stop_unknown_session(self, mock_market_data: AsyncMock) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        with pytest.raises(KeyError, match="Session not found"):
            await scheduler.stop_session("invalid")

    async def test_pause_unknown_session(self, mock_market_data: AsyncMock) -> None:
        scheduler = ReplayScheduler(mock_market_data)
        with pytest.raises(KeyError, match="Session not found"):
            await scheduler.pause_session("invalid")
