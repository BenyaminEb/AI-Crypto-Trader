"""Backtesting Engine — Phase 5.1.

Simulates strategy execution against historical data.
Produces performance reports and equity curves.

Components:
- BacktestEngine: orchestrates full backtest run
- MarketSimulator: simulated order fills with configurable costs
- BacktestRunner: manages multiple backtest executions
- EquityCurve: tracks equity over time
- ReportGenerator: builds performance statistics
"""
from __future__ import annotations

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    BacktestTrade,
    PerformanceReport,
)
from crypto_trader.application.backtesting.engine import BacktestEngine
from crypto_trader.application.backtesting.equity_curve import EquityCurve
from crypto_trader.application.backtesting.reporting import ReportGenerator
from crypto_trader.application.backtesting.runner import BacktestRunner
from crypto_trader.application.backtesting.simulator import MarketSimulator

__all__ = [
    "BacktestConfig",
    "BacktestResult",
    "BacktestTrade",
    "PerformanceReport",
    "BacktestEngine",
    "EquityCurve",
    "ReportGenerator",
    "BacktestRunner",
    "MarketSimulator",
]
