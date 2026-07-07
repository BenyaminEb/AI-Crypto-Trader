"""Portfolio Engine — Phase 4.4.

Read-only metrics from PaperTradingEngine + MarketDataService.
Tracks performance, allocation, P&L.
Registry + Factory + Plugin pattern.
"""
from __future__ import annotations

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
    PortfolioMetrics,
)
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.portfolio.registry import (
    PortfolioMetricFactory,
    PortfolioMetricRegistry,
    get_portfolio_metric_registry,
)
from crypto_trader.application.portfolio.manager import PortfolioManager
from crypto_trader.application.portfolio.allocation import AllocationEngine
from crypto_trader.application.portfolio.rebalancer import Rebalancer
from crypto_trader.application.portfolio.performance import (
    PerformanceTracker,
    PnLCalculator,
)
from crypto_trader.application.portfolio.builtins.total_equity import TotalEquityMetric
from crypto_trader.application.portfolio.builtins.sharpe_ratio import SharpeRatioMetric
from crypto_trader.application.portfolio.builtins.sortino_ratio import SortinoRatioMetric
from crypto_trader.application.portfolio.builtins.max_drawdown import MaxDrawdownMetric
from crypto_trader.application.portfolio.builtins.win_rate import WinRateMetric
from crypto_trader.application.portfolio.builtins.profit_factor import ProfitFactorMetric
from crypto_trader.application.portfolio.builtins.avg_win_loss import AvgWinLossMetric
from crypto_trader.application.portfolio.builtins.exposure import ExposureMetric
from crypto_trader.application.portfolio.builtins.portfolio_value import PortfolioValueMetric
from crypto_trader.application.portfolio.builtins.equity_curve import EquityCurveMetric
from crypto_trader.application.portfolio.builtins.daily_returns import DailyReturnsMetric

__all__ = [
    "BasePortfolioMetric",
    "PortfolioSnapshot",
    "PortfolioMetrics",
    "PortfolioEngine",
    "PortfolioMetricRegistry",
    "PortfolioMetricFactory",
    "get_portfolio_metric_registry",
    "PortfolioManager",
    "AllocationEngine",
    "Rebalancer",
    "PerformanceTracker",
    "PnLCalculator",
    # Builtin metrics
    "TotalEquityMetric",
    "SharpeRatioMetric",
    "SortinoRatioMetric",
    "MaxDrawdownMetric",
    "WinRateMetric",
    "ProfitFactorMetric",
    "AvgWinLossMetric",
    "ExposureMetric",
    "PortfolioValueMetric",
    "EquityCurveMetric",
    "DailyReturnsMetric",
]
