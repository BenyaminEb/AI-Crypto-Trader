"""Forward testing frozen DTOs.

ForwardTestConfig, ForwardTradeComparison, ForwardTestResult,
and ForwardSession — all immutable dataclasses.

These carry no logic. Pure data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ForwardTestConfig:
    """Configuration for a forward test session.

    Defines strategy, exchange, symbols, timeframes,
    duration, initial capital, and trade limits.
    """

    strategy_name: str
    strategy_params: dict[str, Any]
    exchange: str
    symbols: tuple[str, ...]
    timeframes: tuple[str, ...]
    duration_hours: int = 24
    initial_capital: Decimal = Decimal("100000")
    max_trades: int = 100


@dataclass(frozen=True)
class ForwardTradeComparison:
    """Compares expected vs executed trade.

    Captures price, quantity, PnL differences plus
    slippage and execution latency for one trade.
    """

    symbol: str
    side: str
    expected_price: Decimal
    executed_price: Decimal
    expected_quantity: Decimal
    executed_quantity: Decimal
    expected_pnl: Decimal
    executed_pnl: Decimal
    slippage: Decimal
    latency_ms: int = 0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ForwardTestResult:
    """Aggregate result of one forward test run.

    Trades, aggregate PnL, slippage stats, signal
    match rates, and timing metadata.
    """

    config: ForwardTestConfig
    trades: tuple[ForwardTradeComparison, ...]
    total_expected_pnl: Decimal
    total_executed_pnl: Decimal
    total_slippage: Decimal
    avg_slippage_bps: Decimal
    avg_latency_ms: Decimal
    win_rate: Decimal
    total_signals: int
    executed_signals: int
    signal_match_rate: Decimal
    started_at: datetime
    completed_at: datetime
    status: str = "completed"


@dataclass(frozen=True)
class ForwardSession:
    """Lifecycle record for one forward test session.

    Transitions: created -> running -> completed.
    Holds config and optional result.
    """

    session_id: str
    config: ForwardTestConfig
    status: str = "created"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: ForwardTestResult | None = None
