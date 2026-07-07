"""Tests for node base DTOs and enums."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.node.base import (
    EnvironmentMode,
    NodeConfiguration,
    NodeContext,
    NodeState,
)


class TestEnvironmentMode:
    def test_values(self) -> None:
        assert EnvironmentMode.BACKTEST.value == "backtest"
        assert EnvironmentMode.PAPER.value == "paper"
        assert EnvironmentMode.SANDBOX.value == "sandbox"
        assert EnvironmentMode.LIVE.value == "live"

    def test_members(self) -> None:
        assert set(EnvironmentMode.__members__) == {
            "BACKTEST", "PAPER", "SANDBOX", "LIVE"
        }


class TestNodeState:
    def test_values(self) -> None:
        assert NodeState.STOPPED.value == "stopped"
        assert NodeState.STARTING.value == "starting"
        assert NodeState.RUNNING.value == "running"
        assert NodeState.STOPPING.value == "stopping"
        assert NodeState.ERROR.value == "error"
        assert NodeState.RECOVERING.value == "recovering"

    def test_members(self) -> None:
        assert set(NodeState.__members__) == {
            "STOPPED", "STARTING", "RUNNING", "STOPPING", "ERROR", "RECOVERING"
        }


class TestNodeConfiguration:
    def test_frozen_dataclass_with_defaults(self) -> None:
        config = NodeConfiguration(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
            exchange="binance",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            strategies=("strat-a",),
        )
        assert config.node_id == "node-1"
        assert config.initial_capital == Decimal("100000")
        assert config.max_concurrent_tasks == 10
        assert config.heartbeat_interval_seconds == 5.0
        assert config.health_check_interval_seconds == 30.0
        assert config.reconciliation_interval_seconds == 60.0
        assert config.max_order_retries == 3

    def test_immutability(self) -> None:
        config = NodeConfiguration(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
            exchange="binance",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            strategies=("strat-a",),
        )
        with pytest.raises(AttributeError):
            config.node_id = "other"  # type: ignore[misc]

    def test_custom_values(self) -> None:
        config = NodeConfiguration(
            node_id="node-2",
            environment=EnvironmentMode.LIVE,
            exchange="kraken",
            symbols=("ETH/USDT", "BTC/USDT"),
            timeframes=("15m", "1h", "4h"),
            strategies=("strat-a", "strat-b"),
            initial_capital=Decimal("50000"),
            max_concurrent_tasks=5,
            heartbeat_interval_seconds=10.0,
        )
        assert config.initial_capital == Decimal("50000")
        assert config.max_concurrent_tasks == 5


class TestNodeContext:
    def test_construction_and_defaults(self) -> None:
        ctx = NodeContext(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
        )
        assert ctx.node_id == "node-1"
        assert ctx.environment == EnvironmentMode.PAPER
        assert ctx.state == NodeState.STOPPED
        assert ctx.started_at is None
        assert ctx.stopped_at is None
        assert ctx.total_signals_processed == 0
        assert ctx.total_orders_submitted == 0
        assert ctx.total_errors == 0
        assert ctx.uptime_seconds == 0.0

    def test_mutable(self) -> None:
        ctx = NodeContext(
            node_id="node-1",
            environment=EnvironmentMode.PAPER,
        )
        ctx.total_errors = 5
        assert ctx.total_errors == 5
        ctx.state = NodeState.RUNNING
        assert ctx.state == NodeState.RUNNING
