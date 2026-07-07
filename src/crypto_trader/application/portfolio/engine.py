"""PortfolioEngine — central portfolio orchestration.

Reads state from PaperTradingEngine and MarketDataService.
Computes metrics via plugin system.
Never mutates trading state.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Callable

from crypto_trader.application.paper_trading.engine import (
    PaperTradingEngine,
)
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.portfolio.allocation import AllocationEngine
from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioMetrics,
    PortfolioSnapshot,
)
from crypto_trader.application.portfolio.manager import PortfolioManager
from crypto_trader.application.portfolio.performance import (
    PerformanceTracker,
)
from crypto_trader.application.portfolio.rebalancer import Rebalancer
from crypto_trader.application.portfolio.registry import (
    PortfolioMetricFactory,
    PortfolioMetricRegistry,
    get_portfolio_metric_registry,
)


class PortfolioEngine:
    """Central portfolio management.

    Reads from PaperTradingEngine only.
    Computes metrics through plugin system.
    """

    def __init__(
        self,
        trading_engine: PaperTradingEngine,
        market_data: MarketDataService,
        registry: PortfolioMetricRegistry | None = None,
        factory: PortfolioMetricFactory | None = None,
        manager: PortfolioManager | None = None,
        performance: PerformanceTracker | None = None,
        allocation: AllocationEngine | None = None,
        rebalancer: Rebalancer | None = None,
    ) -> None:
        self._trading = trading_engine
        self._market_data = market_data
        self._registry = registry or get_portfolio_metric_registry()
        self._factory = factory or PortfolioMetricFactory(self._registry)
        self._manager = manager or PortfolioManager(trading_engine)
        self._performance = performance or PerformanceTracker()
        self._allocation = allocation or AllocationEngine()
        self._rebalancer = rebalancer or Rebalancer()
        self._snapshot_history: list[PortfolioSnapshot] = []

    @property
    def registry(self) -> PortfolioMetricRegistry:
        return self._registry

    @property
    def factory(self) -> PortfolioMetricFactory:
        return self._factory

    @property
    def manager(self) -> PortfolioManager:
        return self._manager

    @property
    def performance(self) -> PerformanceTracker:
        return self._performance

    @property
    def allocation(self) -> AllocationEngine:
        return self._allocation

    @property
    def rebalancer(self) -> Rebalancer:
        return self._rebalancer

    @property
    def snapshot_history(self) -> tuple[PortfolioSnapshot, ...]:
        return tuple(self._snapshot_history)

    def register_metric(self, metric_cls: type[BasePortfolioMetric]) -> None:
        dummy = metric_cls()
        self._registry.register(dummy.name, metric_cls)

    def list_metrics(self) -> list[str]:
        return self._registry.list()

    async def take_snapshot(self) -> PortfolioSnapshot:
        """Take a portfolio snapshot and record it."""
        snap = await self._manager.snapshot()
        self._snapshot_history.append(snap)
        self._performance.record_equity(snap.total_equity)
        return snap

    async def compute_metrics(
        self,
        metric_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """Compute selected portfolio metrics."""
        names = metric_names or self._registry.list()
        snap = await self.take_snapshot() if not self._snapshot_history else self._snapshot_history[-1]
        history = tuple(self._snapshot_history)

        results: dict[str, Any] = {}
        for name in names:
            try:
                metric = self._factory.create(name)
                value = await metric.compute(snap, history)
                results[name] = value
            except Exception:
                results[name] = None
        return results

    async def aggregate_metrics(self) -> PortfolioMetrics:
        """Compute all metrics and return a PortfolioMetrics DTO."""
        snap = await self.take_snapshot()
        pm = self._trading.position_manager

        return PortfolioMetrics(
            total_equity=snap.total_equity,
            cash_balance=snap.cash_balance,
            realized_pnl=snap.realized_pnl,
            unrealized_pnl=snap.unrealized_pnl,
            total_pnl=snap.total_pnl,
            total_commission=self._trading.portfolio.total_commission,
            open_position_count=snap.open_position_count,
            win_rate=self._performance.sharpe_ratio(),  # Placeholder
            profit_factor=Decimal("0"),
            sharpe_ratio=self._performance.sharpe_ratio(),
            sortino_ratio=self._performance.sortino_ratio(),
            max_drawdown=self._performance.max_drawdown(),
            exposure=sum(Decimal(str(p.get("quantity", "0"))) * Decimal(str(p.get("current_price", "0"))) for p in snap.open_positions),
            portfolio_value=snap.total_equity,
        )
