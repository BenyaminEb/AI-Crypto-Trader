"""Tests for ReplayEngine.

replay() yields ReplayTick objects chronologically.
replay_with_strategy() integrates with strategy engines.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.replay.base import ReplayConfig, ReplayTick
from crypto_trader.application.replay.engine import ReplayEngine
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.application.risk.engine import RiskEngine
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


def make_candle_series(n: int, start: datetime, step_minutes: int = 1) -> list[OHLCV]:
    """Create n candles in chronological order."""
    return [
        make_ohlcv(
            datetime.fromtimestamp(
                start.timestamp() + i * step_minutes * 60, tz=timezone.utc,
            ),
        )
        for i in range(n)
    ]


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def end() -> datetime:
    return datetime(2025, 1, 1, 12, 5, tzinfo=timezone.utc)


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
    md = AsyncMock(spec=MarketDataService)
    candles = make_candle_series(5, start, 1)
    md.get_ohlcv = AsyncMock(return_value=candles)
    return md


@pytest.fixture
def mock_indicator_engine() -> MagicMock:
    return MagicMock()


@pytest.fixture
def mock_strategy_engine() -> MagicMock:
    return MagicMock()


@pytest.fixture
def mock_risk_engine() -> MagicMock:
    return MagicMock()


# ── Tests: replay() ─────────────────────────────────────────────────


class TestReplayEngineReplay:
    async def test_replay_yields_tick_objects(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        ticks: list[ReplayTick] = []
        async for tick in engine.replay(config):
            ticks.append(tick)

        assert len(ticks) > 0
        for t in ticks:
            assert isinstance(t, ReplayTick)

    async def test_replay_yields_all_candles(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        ticks: list[ReplayTick] = []
        async for tick in engine.replay(config):
            ticks.append(tick)

        assert len(ticks) == 5

    async def test_replay_ticks_are_chronological(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        timestamps: list[datetime] = []
        async for tick in engine.replay(config):
            timestamps.append(tick.timestamp)

        assert timestamps == sorted(timestamps)

    async def test_replay_tick_has_candle(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        async for tick in engine.replay(config):
            assert tick.ohlcv is not None
            break

    async def test_replay_with_single_candle(
        self, mock_market_data: AsyncMock, start: datetime, end: datetime,
    ) -> None:
        single_config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
            speed=1000,
        )
        md = AsyncMock(spec=MarketDataService)
        md.get_ohlcv = AsyncMock(return_value=make_candle_series(1, start, 1))
        engine = ReplayEngine(market_data=md)

        ticks: list[ReplayTick] = []
        async for tick in engine.replay(single_config):
            ticks.append(tick)

        assert len(ticks) == 1

    async def test_replay_empty_data(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        md = AsyncMock(spec=MarketDataService)
        md.get_ohlcv = AsyncMock(return_value=[])
        engine = ReplayEngine(market_data=md)

        ticks: list[ReplayTick] = []
        async for tick in engine.replay(config):
            ticks.append(tick)

        assert len(ticks) == 0

    async def test_replay_tick_index_increments(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        indices: list[int] = []
        async for tick in engine.replay(config):
            indices.append(tick.tick_index)

        assert indices == [0, 1, 2, 3, 4]

    async def test_replay_symbol_and_timestamp(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        async for tick in engine.replay(config):
            assert tick.symbol == "BTC/USDT"
            assert isinstance(tick.timestamp, datetime)
            break

    async def test_replay_fetches_data_correctly(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)
        async for _ in engine.replay(config):
            pass

        mock_market_data.get_ohlcv.assert_awaited_once_with(
            exchange="toobit",
            symbol="BTC/USDT",
            interval="1m",
            limit=1000,
        )

    async def test_replay_with_multiple_symbols(
        self, start: datetime, end: datetime,
    ) -> None:
        multi_config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT", "ETH/USDT"),
            timeframe="1m",
            start_date=start,
            end_date=end,
            speed=1000,
        )
        md = AsyncMock(spec=MarketDataService)

        btc_candles = make_candle_series(3, start, 1)
        eth_candles = make_candle_series(3, start, 1)

        def get_ohlcv_side_effect(exchange, symbol, interval, limit=1000):
            if symbol == "BTC/USDT":
                return btc_candles
            return eth_candles

        md.get_ohlcv = AsyncMock(side_effect=get_ohlcv_side_effect)
        engine = ReplayEngine(market_data=md)

        ticks: list[ReplayTick] = []
        async for tick in engine.replay(multi_config):
            ticks.append(tick)

        # Should have 6 candles (3 BTC + 3 ETH), interleaved by time
        assert len(ticks) == 6


# ── Tests: replay_with_strategy() ──────────────────────────────────


class TestReplayEngineWithStrategy:
    async def test_replay_with_strategy_yields_tuples(
        self,
        config: ReplayConfig,
        mock_market_data: AsyncMock,
        mock_indicator_engine: MagicMock,
        mock_strategy_engine: MagicMock,
        mock_risk_engine: MagicMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)

        results: list = []
        async for tick_result in engine.replay_with_strategy(
            config,
            strategy_engine=mock_strategy_engine,
            indicator_engine=mock_indicator_engine,
            risk_engine=mock_risk_engine,
        ):
            results.append(tick_result)

        assert len(results) > 0
        for item in results:
            assert isinstance(item, tuple)
            assert len(item) == 2
            assert isinstance(item[0], ReplayTick)

    async def test_replay_with_strategy_calls_engines(
        self,
        config: ReplayConfig,
        mock_market_data: AsyncMock,
        mock_indicator_engine: MagicMock,
        mock_strategy_engine: MagicMock,
        mock_risk_engine: MagicMock,
    ) -> None:
        engine = ReplayEngine(market_data=mock_market_data)

        async for _ in engine.replay_with_strategy(
            config,
            strategy_engine=mock_strategy_engine,
            indicator_engine=mock_indicator_engine,
            risk_engine=mock_risk_engine,
        ):
            pass

        # indicator_engine.update should have been called for each tick
        assert mock_indicator_engine.update.call_count == 5
        # strategy_engine.evaluate should have been called for each tick
        assert mock_strategy_engine.evaluate.call_count == 5
        # risk_engine.check should have been called for each tick
        assert mock_risk_engine.check.call_count == 5

    async def test_replay_with_strategy_risk_result(
        self,
        config: ReplayConfig,
        mock_market_data: AsyncMock,
        mock_indicator_engine: MagicMock,
        mock_strategy_engine: MagicMock,
        mock_risk_engine: MagicMock,
    ) -> None:
        mock_risk_engine.check.return_value = {"approved": True}
        engine = ReplayEngine(market_data=mock_market_data)

        async for tick, risk_result in engine.replay_with_strategy(
            config,
            strategy_engine=mock_strategy_engine,
            indicator_engine=mock_indicator_engine,
            risk_engine=mock_risk_engine,
        ):
            assert risk_result == {"approved": True}
            break

    async def test_replay_with_strategy_empty_data(
        self,
        mock_market_data: AsyncMock,
        mock_indicator_engine: MagicMock,
        mock_strategy_engine: MagicMock,
        mock_risk_engine: MagicMock,
        start: datetime,
        end: datetime,
    ) -> None:
        md = AsyncMock(spec=MarketDataService)
        md.get_ohlcv = AsyncMock(return_value=[])
        engine = ReplayEngine(market_data=md)

        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=start,
            end_date=end,
            speed=1000,
        )

        results: list = []
        async for item in engine.replay_with_strategy(
            config,
            strategy_engine=mock_strategy_engine,
            indicator_engine=mock_indicator_engine,
            risk_engine=mock_risk_engine,
        ):
            results.append(item)

        assert len(results) == 0


# ── Tests: helper functions ─────────────────────────────────────────


class TestReplayEngineHelpers:
    async def test_candle_time_extraction(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        """_candle_time should extract open_time from candle."""
        engine = ReplayEngine(market_data=mock_market_data)
        async for tick in engine.replay(config):
            assert isinstance(tick.timestamp, datetime)
            break

    async def test_timeframe_seconds(
        self, config: ReplayConfig, mock_market_data: AsyncMock,
    ) -> None:
        """Private _timeframe_seconds should parse correctly."""
        from crypto_trader.application.replay.engine import _timeframe_seconds
        assert _timeframe_seconds("1m") == 60.0
        assert _timeframe_seconds("5m") == 300.0
        assert _timeframe_seconds("1h") == 3600.0
        assert _timeframe_seconds("1d") == 86400.0
        assert _timeframe_seconds("1w") == 604800.0
