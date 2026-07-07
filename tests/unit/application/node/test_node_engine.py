"""Tests for TradingNode."""
from __future__ import annotations

import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from crypto_trader.application.node.base import (
    EnvironmentMode,
    NodeConfiguration,
    NodeState,
)
from crypto_trader.application.node.engine import TradingNode
from crypto_trader.application.node.node_lifecycle import NodeLifecycle


@pytest_asyncio.fixture
async def node() -> TradingNode:
    config = NodeConfiguration(
        node_id="node-1",
        environment=EnvironmentMode.PAPER,
        exchange="binance",
        symbols=("BTC/USDT",),
        timeframes=("1h",),
        strategies=("strat-a",),
    )

    kernel = AsyncMock()
    kernel.run = AsyncMock()
    kernel.stop = AsyncMock()

    lifecycle = NodeLifecycle(config)

    supervisor = AsyncMock()
    supervisor.supervise = AsyncMock()
    supervisor.shutdown = AsyncMock()

    return TradingNode(
        config=config,
        kernel=kernel,
        supervisor=supervisor,
        lifecycle=lifecycle,
    )


class TestTradingNode:
    @pytest.mark.asyncio
    async def test_constructor_wiring(self, node: TradingNode) -> None:
        assert node.state == NodeState.STOPPED
        assert node.config.node_id == "node-1"
        assert node.kernel is not None

    @pytest.mark.asyncio
    async def test_start_changes_state(self, node: TradingNode) -> None:
        # Start runs the kernel which loops forever; stop quickly
        node._kernel.run = AsyncMock()  # will return immediately

        task = asyncio.create_task(node.start())
        await asyncio.sleep(0.05)
        # Kernel was started
        node._kernel.run.assert_called_once()
        node._running = False
        task.cancel()

    @pytest.mark.asyncio
    async def test_stop(self, node: TradingNode) -> None:
        # Start lifecycle first so we're in RUNNING
        await node._lifecycle.start()
        await node.stop()
        node._kernel.stop.assert_called_once()
        node._supervisor.shutdown.assert_called_once()

    @pytest.mark.asyncio
    async def test_restart(self, node: TradingNode) -> None:
        node._kernel.run = AsyncMock()
        node._kernel.stop = AsyncMock()
        node._supervisor.shutdown = AsyncMock()
        node._supervisor.supervise = AsyncMock()
        node._lifecycle.stop = AsyncMock()
        node._lifecycle.start = AsyncMock()

        await node.restart()
        node._kernel.stop.assert_called_once()
        node._kernel.run.assert_called_once()

    @pytest.mark.asyncio
    async def test_status(self, node: TradingNode) -> None:
        status = node.status()
        assert "node_id" in status
        assert status["node_id"] == "node-1"
        assert "state" in status
        assert "environment" in status
        assert "symbols" in status
        assert "strategies" in status
        assert "uptime_seconds" in status
