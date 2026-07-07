"""Frozen DTOs for optimization engine.

ParameterSpace, OptimizationJob, OptimizationResult, OptimizationReport.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ParameterSpace:
    """Defines search space for strategy parameters."""

    param_name: str
    param_type: str  # "int", "decimal", "categorical"
    min_value: Any = None
    max_value: Any = None
    step: Any = None
    categories: tuple[Any, ...] = ()

    def generate_values(self) -> list[Any]:
        """Generate all values in this space (for grid search)."""
        if self.param_type == "categorical":
            return list(self.categories)

        if self.min_value is None or self.max_value is None:
            return []

        if self.param_type == "int":
            step = self.step if self.step is not None else 1
            return list(range(int(self.min_value), int(self.max_value) + 1, int(step)))

        if self.param_type == "decimal":
            step = self.step if self.step is not None else Decimal("0.1")
            values: list[Any] = []
            current = Decimal(str(self.min_value))
            max_val = Decimal(str(self.max_value))
            step_dec = Decimal(str(step))
            while current <= max_val:
                values.append(current)
                current += step_dec
            return values

        return []


@dataclass(frozen=True)
class OptimizationJob:
    """Configuration for a single optimization run."""

    job_id: str
    strategy_name: str
    parameters: tuple[ParameterSpace, ...]
    backtest_config: Any  # BacktestConfig
    objective: str  # "sharpe", "pnl", "profit_factor", "max_drawdown", "sortino", "win_rate"
    method: str  # "grid", "random", "bayesian"
    max_iterations: int = 0  # 0 = all (grid only)
    status: str = "created"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class OptimizationResult:
    """Single parameter combination evaluation result."""

    parameters: dict[str, Any]
    objective_value: Decimal
    performance: Any | None  # PerformanceReport
    iteration: int = 0


@dataclass(frozen=True)
class OptimizationReport:
    """Complete report for an optimization job."""

    job: OptimizationJob
    results: tuple[OptimizationResult, ...]
    best_result: OptimizationResult | None
    total_evaluations: int
    duration_seconds: float
    completed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
