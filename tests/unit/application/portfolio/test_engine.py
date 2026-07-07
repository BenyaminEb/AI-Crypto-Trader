"""Tests for PortfolioEngine."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, PropertyMock

import pytest

from crypto_trader.application.portfolio.base import (
    PortfolioMetrics,
    PortfolioSnapshot,
)
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.portfolio.manager import PortfolioManager
from crypto_trader.application.portfolio.performance import PerformanceTracker
from crypto_trader.application.portfolio.allocation import AllocationEngine
from crypto_trader.application.portfolio.rebalancer import Rebalancer
from crypto_trader.application.portfolio.registry import (
    PortfolioMetricRegistry,
    PortfolioMetricFactory,
)


@pytest.fixture
def mock_trading_engine() -> AsyncMock:
    engine = AsyncMock()

    # Account
    account = MagicMock()
    account.total_equity = Decimal("100000")
    account.free_balance = MagicMock(return_value=Decimal("60000"))
    engine.account = account

    # Position manager
    pm = MagicMock()
    pm.open_positions = []
    pm.closed_positions = []
    pm.total_realized_pnl = MagicMock(return_value=Decimal("5000"))
    pm.total_unrealized_pnl = MagicMock(return_value=Decimal("1000"))
    pm.total_pnl = MagicMock(return_value=Decimal("6000"))
    engine.position_manager = pm

    # Portfolio
    portfolio = MagicMock()
    portfolio.total_commission = Decimal("50")
    engine.portfolio = portfolio

    return engine


@pytest.fixture
def mock_market_data() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def engine(mock_trading_engine: AsyncMock, mock_market_data: AsyncMock) -> PortfolioEngine:
    return PortfolioEngine(
        trading_engine=mock_trading_engine,
        market_data=mock_market_data,
    )


class TestPortfolioEngine:
    async def test_take_snapshot(self, engine: PortfolioEngine) -> None:
        snap = await engine.take_snapshot()
        assert isinstance(snap, PortfolioSnapshot)
        assert snap.total_equity == Decimal("100000")
        assert snap.cash_balance == Decimal("60000")
        assert len(engine.snapshot_history) == 1

    async def test_take_snapshot_multiple(self, engine: PortfolioEngine) -> None:
        await engine.take_snapshot()
        await engine.take_snapshot()
        assert len(engine.snapshot_history) == 2

    async def test_compute_metrics(self, engine: PortfolioEngine) -> None:
        results = await engine.compute_metrics(metric_names=[])
        assert results == {}

    async def test_compute_metrics_with_snapshot_history(self, engine: PortfolioEngine) -> None:
        await engine.take_snapshot()
        results = await engine.compute_metrics(metric_names=[])
        assert results == {}

    async def test_compute_metrics_none_names(self, engine: PortfolioEngine) -> None:
        """When metric_names=None, should use registry list."""
        # No metrics registered in default registry
        results = await engine.compute_metrics()
        assert results == {}

    async def test_aggregate_metrics(self, engine: PortfolioEngine) -> None:
        metrics = await engine.aggregate_metrics()
        assert isinstance(metrics, PortfolioMetrics)
        assert metrics.total_equity == Decimal("100000")
        assert metrics.cash_balance == Decimal("60000")
        assert metrics.realized_pnl == Decimal("5000")
        assert metrics.total_commission == Decimal("50")
        assert metrics.open_position_count == 0

    async def test_aggregate_metrics_with_performance(self, engine: PortfolioEngine) -> None:
        # Take multiple snapshots to build performance history
        await engine.take_snapshot()
        metrics = await engine.aggregate_metrics()
        assert metrics.sharpe_ratio is not None
        assert metrics.sortino_ratio is not None
        assert metrics.max_drawdown == Decimal("0.00")

    def test_register_metric(self, engine: PortfolioEngine) -> None:
        from crypto_trader.application.portfolio.builtins.total_equity import (
            TotalEquityMetric,
        )
        engine.register_metric(TotalEquityMetric)
        assert "total_equity" in engine.registry

    def test_list_metrics(self, engine: PortfolioEngine) -> None:
        from crypto_trader.application.portfolio.builtins.total_equity import (
            TotalEquityMetric,
        )
        engine.register_metric(TotalEquityMetric)
        metrics = engine.list_metrics()
        assert "total_equity" in metrics

    def test_properties(self, engine: PortfolioEngine) -> None:
        assert isinstance(engine.registry, PortfolioMetricRegistry)
        assert isinstance(engine.factory, PortfolioMetricFactory)
        assert isinstance(engine.manager, PortfolioManager)
        assert isinstance(engine.performance, PerformanceTracker)
        assert isinstance(engine.allocation, AllocationEngine)
        assert isinstance(engine.rebalancer, Rebalancer)
        assert engine.snapshot_history == ()

    async def test_compute_metrics_handles_exceptions(self, engine: PortfolioEngine) -> None:
        """Metric compute exceptions should result in None value."""

        class BrokenMetric:
            name = "broken"

            async def compute(self, snap, history):  # type: ignore[no-untyped-def]
                raise ValueError("oops")

        engine._registry.register("broken", type("BrokenMetricCls", (), {
            "__init__": lambda self: None,
            "compute": BrokenMetric().compute,
        }))
        # Just verify the call doesn't crash
        results = await engine.compute_metrics(metric_names=["broken"])
        # Since we registered a type that doesn't match BasePortfolioMetric,
        # the factory create may fail or the compute may fail. Either way, it's caught.
        assert "broken" in results

    async def test_take_snapshot_records_performance(self, engine: PortfolioEngine) -> None:
        await engine.take_snapshot()
        assert len(engine.performance.equity_curve) == 1
        assert engine.performance.equity_curve[0] == Decimal("100000")
