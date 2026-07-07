"""Tests for TradingKernel."""
from __future__ import annotations

import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from crypto_trader.application.node.base import (
    EnvironmentMode,
    NodeConfiguration,
)
from crypto_trader.application.node.kernel import TradingKernel


@pytest_asyncio.fixture
async def kernel() -> TradingKernel:
    config = NodeConfiguration(
        node_id="node-1",
        environment=EnvironmentMode.PAPER,
        exchange="binance",
        symbols=("BTC/USDT",),
        timeframes=("1h",),
        strategies=("strat-a",),
    )

    indicators = AsyncMock()
    indicators.compute.return_value = {"rsi": 50.0}

    strategies = AsyncMock()
    strategies.evaluate.return_value = None  # No signal

    risk = AsyncMock()

    execution = AsyncMock()

    portfolio = AsyncMock()

    market_data = AsyncMock()
    market_data.get_data.return_value = {"close": [50000]}

    return TradingKernel(
        config=config,
        indicator_engine=indicators,
        strategy_engine=strategies,
        risk_engine=risk,
        execution_engine=execution,
        portfolio_engine=portfolio,
        market_data=market_data,
    )


class TestTradingKernel:
    @pytest.mark.asyncio
    async def test_kernel_start_stop(self, kernel: TradingKernel) -> None:
        assert not kernel.is_running

        # Start in background — it loops forever
        task = asyncio.create_task(kernel.run())
        await asyncio.sleep(0.05)  # Let it iterate once
        assert kernel.is_running

        await kernel.stop()
        await task
        assert not kernel.is_running

    @pytest.mark.asyncio
    async def test_context(self, kernel: TradingKernel) -> None:
        assert kernel.context is None

    @pytest.mark.asyncio
    async def test_error_handled_gracefully(self) -> None:
        config = NodeConfiguration(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
            exchange="binance",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            strategies=("strat-a",),
        )

        market_data = AsyncMock()
        market_data.get_data.side_effect = Exception("Data fetch failed")

        kernel = TradingKernel(
            config=config,
            indicator_engine=AsyncMock(),
            strategy_engine=AsyncMock(),
            risk_engine=AsyncMock(),
            execution_engine=AsyncMock(),
            portfolio_engine=AsyncMock(),
            market_data=market_data,
        )

        # Start and let it hit the error — should not crash
        task = asyncio.create_task(kernel.run())
        await asyncio.sleep(0.05)
        await kernel.stop()
        await task
        # Kernel survived
        assert not kernel.is_running

    @pytest.mark.asyncio
    async def test_no_data_skips(self) -> None:
        config = NodeConfiguration(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
            exchange="binance",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            strategies=("strat-a",),
        )

        market_data = AsyncMock()
        market_data.get_data.return_value = None

        strategies = AsyncMock()
        strategies.evaluate = AsyncMock()

        kernel = TradingKernel(
            config=config,
            indicator_engine=AsyncMock(),
            strategy_engine=strategies,
            risk_engine=AsyncMock(),
            execution_engine=AsyncMock(),
            portfolio_engine=AsyncMock(),
            market_data=market_data,
        )

        task = asyncio.create_task(kernel.run())
        await asyncio.sleep(0.05)
        await kernel.stop()
        await task
        # No data -> no strategy evaluation
        strategies.evaluate.assert_not_called()

    @pytest.mark.asyncio
    async def test_kernel_stop_when_not_running(self, kernel: TradingKernel) -> None:
        # Should not raise
        await kernel.stop()
