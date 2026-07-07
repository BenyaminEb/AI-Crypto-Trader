"""Immutable DTOs for backtesting.

BacktestConfig, BacktestTrade, PerformanceReport, BacktestResult.
All frozen dataclasses.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class BacktestConfig:
    """Configuration for a single backtest run."""

    start_date: datetime
    end_date: datetime
    initial_capital: Decimal = Decimal("100000")
    commission_pct: Decimal = Decimal("0.001")
    slippage_pct: Decimal = Decimal("0.001")
    latency_ms: int = 100
    partial_fill_probability: Decimal = Decimal("0.0")
    symbols: tuple[str, ...] = ()
    timeframes: tuple[str, ...] = ()
    exchange: str = "paper"


@dataclass(frozen=True)
class BacktestTrade:
    """A single completed trade from the backtest."""

    entry_time: datetime
    exit_time: datetime
    symbol: str
    side: str  # LONG / SHORT
    entry_price: Decimal
    exit_price: Decimal
    quantity: Decimal
    gross_pnl: Decimal
    net_pnl: Decimal
    commission: Decimal
    slippage: Decimal
    duration: str  # human-readable duration string
    exit_reason: str = "signal"


@dataclass(frozen=True)
class PerformanceReport:
    """Aggregate performance statistics for a backtest run."""

    total_return: Decimal
    total_return_pct: Decimal
    annualized_return: Decimal
    max_drawdown: Decimal
    max_drawdown_pct: Decimal
    sharpe_ratio: Decimal
    sortino_ratio: Decimal
    win_rate: Decimal
    profit_factor: Decimal
    total_trades: int
    winning_trades: int
    losing_trades: int
    avg_win: Decimal
    avg_loss: Decimal
    largest_win: Decimal
    largest_loss: Decimal
    avg_holding_bars: Decimal
    commission_total: Decimal
    slippage_total: Decimal
    start_date: datetime
    end_date: datetime
    initial_capital: Decimal
    final_equity: Decimal


@dataclass(frozen=True)
class BacktestResult:
    """Complete result of a backtest execution."""

    config: BacktestConfig
    trades: tuple[BacktestTrade, ...]
    equity_curve: tuple[Decimal, ...]
    equity_timestamps: tuple[datetime, ...]
    performance: PerformanceReport
    strategy_name: str
    strategy_params: dict[str, Any]
    total_bars: int = 0
