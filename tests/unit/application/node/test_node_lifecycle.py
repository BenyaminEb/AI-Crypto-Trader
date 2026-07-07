"""Tests for NodeLifecycle."""
from __future__ import annotations

from decimal import Decimal

import pytest
import pytest_asyncio

from crypto_trader.application.node.base import (
    EnvironmentMode,
    NodeConfiguration,
    NodeState,
)
from crypto_trader.application.node.node_lifecycle import NodeLifecycle
from crypto_trader.application.node.node_state import (
    IllegalNodeTransition,
)


@pytest_asyncio.fixture
async def lifecycle() -> NodeLifecycle:
    config = NodeConfiguration(
        node_id="node-1",
        environment=EnvironmentMode.PAPER,
        exchange="binance",
        symbols=("BTC/USDT",),
        timeframes=("1h",),
        strategies=("strat-a",),
    )
    return NodeLifecycle(config)


class TestNodeLifecycle:
    @pytest.mark.asyncio
    async def test_lifecycle_starts_at_stopped(
        self, lifecycle: NodeLifecycle
    ) -> None:
        assert lifecycle.state == NodeState.STOPPED

    @pytest.mark.asyncio
    async def test_start_transitions_to_running(
        self, lifecycle: NodeLifecycle
    ) -> None:
        ctx = await lifecycle.start()
        assert lifecycle.state == NodeState.RUNNING
        assert ctx.state == NodeState.RUNNING
        assert ctx.started_at is not None
        assert ctx.uptime_seconds == 0.0

    @pytest.mark.asyncio
    async def test_stop_returns_context_with_uptime(
        self, lifecycle: NodeLifecycle
    ) -> None:
        await lifecycle.start()
        ctx = await lifecycle.stop()
        assert lifecycle.state == NodeState.STOPPED
        assert ctx.state == NodeState.STOPPED
        assert ctx.stopped_at is not None
        assert ctx.uptime_seconds > 0.0

    @pytest.mark.asyncio
    async def test_set_error(self, lifecycle: NodeLifecycle) -> None:
        await lifecycle.start()
        lifecycle.set_error()
        assert lifecycle.state == NodeState.ERROR
        assert lifecycle.context.state == NodeState.ERROR
        assert lifecycle.context.total_errors == 1

    @pytest.mark.asyncio
    async def test_recover_from_error(self, lifecycle: NodeLifecycle) -> None:
        await lifecycle.start()
        lifecycle.set_error()
        # ERROR -> RECOVERING
        lifecycle.set_recovering()
        assert lifecycle.state == NodeState.RECOVERING

    @pytest.mark.asyncio
    async def test_multiple_start_stop_cycles(
        self, lifecycle: NodeLifecycle
    ) -> None:
        await lifecycle.start()
        await lifecycle.stop()
        assert lifecycle.state == NodeState.STOPPED

        await lifecycle.start()
        assert lifecycle.state == NodeState.RUNNING
        await lifecycle.stop()
        assert lifecycle.state == NodeState.STOPPED

    @pytest.mark.asyncio
    async def test_invalid_transition_raises(
        self, lifecycle: NodeLifecycle
    ) -> None:
        # STOPPED -> ERROR is invalid
        with pytest.raises(IllegalNodeTransition):
            lifecycle.set_error()

    @pytest.mark.asyncio
    async def test_pause_delegates_to_stop(
        self, lifecycle: NodeLifecycle
    ) -> None:
        await lifecycle.start()
        ctx = await lifecycle.pause()
        assert lifecycle.state == NodeState.STOPPED

    @pytest.mark.asyncio
    async def test_resume_delegates_to_start(
        self, lifecycle: NodeLifecycle
    ) -> None:
        ctx = await lifecycle.resume()
        assert lifecycle.state == NodeState.RUNNING

    @pytest.mark.asyncio
    async def test_config_property(self, lifecycle: NodeLifecycle) -> None:
        assert lifecycle.config.node_id == "node-1"

    @pytest.mark.asyncio
    async def test_context_property(self, lifecycle: NodeLifecycle) -> None:
        ctx = lifecycle.context
        assert ctx.node_id == "node-1"
