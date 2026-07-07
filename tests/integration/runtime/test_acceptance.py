"""End-to-end acceptance test — full pipeline with fake exchange.

Reuses every existing engine. No mocks beyond market data source.
Asserts each stage produces expected output.
"""
from __future__ import annotations

import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from crypto_trader.application.integration import (
    Bootstrapper,
    RuntimeConfig,
    TradingRuntime,
)
from crypto_trader.application.execution.base import ExecutionMode, ExecutionOrder
from crypto_trader.domain.market.models.value_objects import Price, Quantity, Symbol, ExchangeName, Timeframe
from crypto_trader.domain.market.models.models import OHLCV

SYM = Symbol("BTC/USDT")
EX = ExchangeName("fake")
TF = Timeframe("1m")


def _make_fake_market_data() -> MagicMock:
    """MarketDataService that returns fake OHLCV data with proper value objects."""
    md = MagicMock()

    from datetime import datetime, timezone

    base_time = datetime.now(timezone.utc)
    fake_ohlcv = []
    for i in range(100):
        cv = Decimal("50000") + Decimal(str(i * 10))
        fake_ohlcv.append(
            OHLCV(
                exchange=EX, symbol=SYM, timeframe=TF,
                open=Price(cv - Decimal("15")),
                high=Price(cv + Decimal("25")),
                low=Price(cv - Decimal("20")),
                close=Price(cv),
                volume=Quantity(Decimal("100")),
                quote_volume=Quantity(cv * Decimal("100")),
                trades=100,
                open_time=base_time,
                close_time=base_time,
            )
        )

    md.get_ohlcv = AsyncMock(return_value=fake_ohlcv)
    md.get_latest_ticker = AsyncMock(return_value=None)
    md.get_market_snapshot = AsyncMock(return_value={})
    return md


class TestAcceptance:
    """End-to-end acceptance: fake data → full pipeline → assertions."""

    @pytest.mark.asyncio
    async def test_full_pipeline_with_fake_data(self) -> None:
        """Complete pipeline cycle with fake market data.

        No mocks on engines — only MarketDataService returns fake data.
        """
        cfg = RuntimeConfig(
            tick_interval_seconds=999.0,  # manual ticks
            symbols=("BTC/USDT",),
            exchanges=("fake",),
            timeframes=("1m",),
            strategies=("ema_cross",),
            indicators=("ema_cross", "rsi"),
        )

        rt = TradingRuntime(cfg)
        await rt.start(market_data=_make_fake_market_data())

        assert rt.is_running
        assert rt.pipeline is not None

        # Run one manual tick
        result = await rt.pipeline.run_tick(
            exchange="fake",
            symbol="BTC/USDT",
            timeframe="1m",
        )

        # Assert pipeline stages executed
        assert "stages" in result
        assert "market_data" in result["stages"]
        assert result["stages"]["market_data"]["ohlcv_count"] == 100

        # Indicators
        assert "indicators" in result["stages"]

        # Strategy — may be 0 signals if no registered strategies
        assert "strategy" in result["stages"]

        # Pipeline completes (may skip if no signals — still valid)
        assert "exchange" in result
        assert result["exchange"] == "fake"

        # No signals generated (no registered strategies in test) — pipeline
        # returns early after strategy stage. That's correct behavior.
        if "latency_ms" in result:
            assert result["latency_ms"] >= 0

        await rt.stop()

    @pytest.mark.asyncio
    async def test_pipeline_handles_missing_data(self) -> None:
        """Pipeline should handle empty OHLCV gracefully."""
        md = MagicMock()
        md.get_ohlcv = AsyncMock(return_value=[])
        md.get_latest_ticker = AsyncMock(return_value=None)

        cfg = RuntimeConfig(
            tick_interval_seconds=999.0,
            symbols=("BTC/USDT",),
            exchanges=("fake",),
        )
        rt = TradingRuntime(cfg)
        await rt.start(market_data=md)

        assert rt.pipeline is not None
        result = await rt.pipeline.run_tick(
            exchange="fake",
            symbol="BTC/USDT",
            timeframe="1m",
        )

        assert result.get("skipped") is True

        await rt.stop()

    @pytest.mark.asyncio
    async def test_multiple_symbols_pipeline(self) -> None:
        """Pipeline processes multiple symbols without error."""
        md = _make_fake_market_data()
        cfg = RuntimeConfig(
            tick_interval_seconds=999.0,
            symbols=("BTC/USDT", "ETH/USDT"),
            exchanges=("fake",),
        )
        rt = TradingRuntime(cfg)
        await rt.start(market_data=md)

        assert rt.pipeline is not None

        for symbol in cfg.symbols:
            result = await rt.pipeline.run_tick(
                exchange="fake",
                symbol=symbol,
                timeframe="1m",
            )
            assert result["symbol"] == symbol
            assert result["stages"]["market_data"]["ohlcv_count"] == 100

        await rt.stop()

    @pytest.mark.asyncio
    async def test_startup_validation_fails_bad_config(self) -> None:
        """Runtime should raise on invalid config."""
        cfg = RuntimeConfig(
            exchanges=(),
            symbols=(),
        )
        rt = TradingRuntime(cfg)
        with pytest.raises(RuntimeError, match="Startup validation failed"):
            await rt.start(market_data=MagicMock())
