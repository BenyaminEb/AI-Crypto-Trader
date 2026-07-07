"""Tests for NodeSupervisor."""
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
from crypto_trader.application.node.node_lifecycle import NodeLifecycle
from crypto_trader.application.node.node_supervisor import NodeSupervisor


@pytest_asyncio.fixture
async def supervisor() -> NodeSupervisor:
    kernel = AsyncMock()
    kernel.stop = AsyncMock()

    config = NodeConfiguration(
        node_id="node-1",
        environment=EnvironmentMode.PAPER,
        exchange="binance",
        symbols=("BTC/USDT",),
        timeframes=("1h",),
        strategies=("strat-a",),
    )
    lifecycle = NodeLifecycle(config)

    session_manager = AsyncMock()

    heartbeat = MagicMock()
    heartbeat.is_alive = True
    heartbeat.start = AsyncMock()
    heartbeat.stop = AsyncMock()

    health = MagicMock()
    health.get_unhealthy.return_value = []
    health.check_all.return_value = {}

    return NodeSupervisor(
        kernel=kernel,
        lifecycle=lifecycle,
        session_manager=session_manager,
        heartbeat=heartbeat,
        health_monitor=health,
    )


class TestNodeSupervisor:
    @pytest.mark.asyncio
    async def test_healthy_state(self, supervisor: NodeSupervisor) -> None:
        assert not supervisor.is_running
        # Start checks in background
        task = asyncio.create_task(supervisor.supervise())
        await asyncio.sleep(0.05)
        assert supervisor.is_running
        supervisor._running = False
        await task

    @pytest.mark.asyncio
    async def test_shutdown_stops_components(
        self, supervisor: NodeSupervisor
    ) -> None:
        await supervisor.shutdown()
        supervisor._kernel.stop.assert_called_once()
        supervisor._heartbeat.stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_recover_with_alive_heartbeat(
        self, supervisor: NodeSupervisor
    ) -> None:
        # Start lifecycle first so we're in RUNNING, then set error
        await supervisor._lifecycle.start()
        supervisor._lifecycle.set_error()
        assert supervisor._lifecycle.state == NodeState.ERROR

        supervisor._heartbeat.is_alive = True
        await supervisor.recover(Exception("test error"))
        assert supervisor._lifecycle.state == NodeState.RUNNING

    @pytest.mark.asyncio
    async def test_recover_with_dead_heartbeat(
        self, supervisor: NodeSupervisor
    ) -> None:
        # Start lifecycle first so we're in RUNNING, then set error
        await supervisor._lifecycle.start()
        supervisor._lifecycle.set_error()

        supervisor._heartbeat.is_alive = False
        await supervisor.recover(Exception("test error"))
        supervisor._heartbeat.start.assert_called_once()

    @pytest.mark.asyncio
    async def test_unhealthy_triggers_recovery(self) -> None:
        import asyncio
        kernel = AsyncMock()
        kernel.stop = AsyncMock()

        config = NodeConfiguration(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
            exchange="binance",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            strategies=("strat-a",),
        )
        lifecycle = NodeLifecycle(config)
        await lifecycle.start()

        session_manager = AsyncMock()

        heartbeat = MagicMock()
        heartbeat.is_alive = True
        heartbeat.start = AsyncMock()
        heartbeat.stop = AsyncMock()

        health = MagicMock()
        health.get_unhealthy.return_value = ["execution_engine"]
        health.check_all.return_value = {}

        supervisor = NodeSupervisor(
            kernel=kernel,
            lifecycle=lifecycle,
            session_manager=session_manager,
            heartbeat=heartbeat,
            health_monitor=health,
        )

        task = asyncio.create_task(supervisor.supervise())
        await asyncio.sleep(0.05)
        supervisor._running = False
        await task
