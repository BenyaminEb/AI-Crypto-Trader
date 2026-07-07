"""Frozen DTOs for walk-forward analysis.

WalkForwardWindow, WalkForwardResult, WalkForwardReport.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class WalkForwardWindow:
    """Single train/test time window."""

    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime
    window_index: int = 0
    train_bars: int = 0
    test_bars: int = 0


@dataclass(frozen=True)
class WalkForwardResult:
    """Result for one walk-forward window (train opt + test backtest)."""

    window: WalkForwardWindow
    train_result: Any | None  # BacktestResult
    test_result: Any | None  # BacktestResult
    optimal_params: dict[str, Any] = field(default_factory=dict)
    train_performance: dict[str, str] = field(default_factory=dict)
    test_performance: dict[str, str] = field(default_factory=dict)
    parameter_stability: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class WalkForwardReport:
    """Aggregate report across all walk-forward windows."""

    strategy_name: str
    windows: tuple[WalkForwardResult, ...]
    train_windows: tuple[WalkForwardWindow, ...]
    test_windows: tuple[WalkForwardWindow, ...]
    avg_train_metric: Decimal = Decimal("0")
    avg_test_metric: Decimal = Decimal("0")
    overfitting_score: Decimal = Decimal("0")  # 0-100, higher = more overfitting
    parameter_stability: dict[str, Decimal] = field(default_factory=dict)
    total_duration_seconds: float = 0.0
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
