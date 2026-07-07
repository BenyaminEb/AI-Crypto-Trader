"""Tests for optimization DTOs — ParameterSpace, OptimizationJob, OptimizationResult, OptimizationReport."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from crypto_trader.application.optimization.base import (
    OptimizationJob,
    OptimizationReport,
    OptimizationResult,
    ParameterSpace,
)


class TestParameterSpace:
    """Frozen dataclass + generate_values()."""

    def test_frozen(self) -> None:
        s = ParameterSpace(param_name="fast_ma", param_type="int", min_value=5, max_value=50)
        with pytest.raises(AttributeError):
            s.param_name = "other"  # type: ignore[misc]

    def test_generate_values_int_default_step(self) -> None:
        s = ParameterSpace(param_name="period", param_type="int", min_value=1, max_value=5)
        assert s.generate_values() == [1, 2, 3, 4, 5]

    def test_generate_values_int_custom_step(self) -> None:
        s = ParameterSpace(param_name="period", param_type="int", min_value=10, max_value=30, step=10)
        assert s.generate_values() == [10, 20, 30]

    def test_generate_values_decimal_default_step(self) -> None:
        s = ParameterSpace(param_name="ratio", param_type="decimal", min_value="0.5", max_value="1.0")
        vals = s.generate_values()
        assert Decimal("0.5") in vals
        assert Decimal("1.0") in vals
        assert len(vals) == 6  # 0.5, 0.6, 0.7, 0.8, 0.9, 1.0

    def test_generate_values_decimal_custom_step(self) -> None:
        s = ParameterSpace(param_name="ratio", param_type="decimal", min_value="0.0", max_value="1.0", step="0.25")
        vals = s.generate_values()
        assert vals == [Decimal("0.0"), Decimal("0.25"), Decimal("0.5"), Decimal("0.75"), Decimal("1.0")]

    def test_generate_values_categorical(self) -> None:
        s = ParameterSpace(param_name="method", param_type="categorical", categories=("sma", "ema", "wma"))
        assert s.generate_values() == ["sma", "ema", "wma"]

    def test_generate_values_empty_categories(self) -> None:
        s = ParameterSpace(param_name="x", param_type="categorical", categories=())
        assert s.generate_values() == []

    def test_generate_values_none_min_max(self) -> None:
        s = ParameterSpace(param_name="x", param_type="int")
        assert s.generate_values() == []

    def test_generate_values_unknown_type(self) -> None:
        s = ParameterSpace(param_name="x", param_type="unknown", min_value=0, max_value=10)
        assert s.generate_values() == []

    def test_generate_values_single_value_int(self) -> None:
        s = ParameterSpace(param_name="x", param_type="int", min_value=5, max_value=5)
        assert s.generate_values() == [5]


class TestOptimizationJob:
    """Frozen dataclass with defaults."""

    def test_frozen(self) -> None:
        param = ParameterSpace(param_name="p", param_type="int", min_value=1, max_value=10)
        job = OptimizationJob(
            job_id="test-1",
            strategy_name="ma_cross",
            parameters=(param,),
            backtest_config=MagicMock(),
            objective="sharpe",
            method="grid",
        )
        assert job.status == "created"
        assert job.max_iterations == 0
        assert isinstance(job.created_at, datetime)
        with pytest.raises(AttributeError):
            job.job_id = "other"  # type: ignore[misc]

    def test_fields(self) -> None:
        param = ParameterSpace(param_name="p", param_type="int", min_value=1, max_value=10)
        now = datetime.now(timezone.utc)
        job = OptimizationJob(
            job_id="j1", strategy_name="s1", parameters=(param,),
            backtest_config=MagicMock(), objective="pnl", method="random",
            max_iterations=50, status="running", created_at=now,
        )
        assert job.job_id == "j1"
        assert job.strategy_name == "s1"
        assert job.method == "random"
        assert job.max_iterations == 50
        assert job.status == "running"
        assert job.created_at == now


class TestOptimizationResult:
    """Frozen dataclass."""

    def test_frozen(self) -> None:
        r = OptimizationResult(
            parameters={"p": 10}, objective_value=Decimal("1.5"),
            performance=MagicMock(), iteration=1,
        )
        assert r.parameters == {"p": 10}
        assert r.objective_value == Decimal("1.5")
        assert r.iteration == 1
        with pytest.raises(AttributeError):
            r.objective_value = Decimal("2.0")  # type: ignore[misc]

    def test_optional_performance(self) -> None:
        r = OptimizationResult(parameters={}, objective_value=Decimal("0"), performance=None)
        assert r.performance is None


class TestOptimizationReport:
    """Frozen dataclass with best_result selection."""

    def test_frozen(self) -> None:
        job = MagicMock(spec=OptimizationJob)
        best = OptimizationResult(parameters={"p": 20}, objective_value=Decimal("2.0"), performance=None)
        results = (
            OptimizationResult(parameters={"p": 10}, objective_value=Decimal("1.0"), performance=None),
            best,
        )
        report = OptimizationReport(
            job=job, results=results, best_result=best,
            total_evaluations=2, duration_seconds=1.5,
        )
        assert report.total_evaluations == 2
        assert report.duration_seconds == 1.5
        assert report.best_result is best
        assert isinstance(report.completed_at, datetime)
        with pytest.raises(AttributeError):
            report.total_evaluations = 3  # type: ignore[misc]

    def test_best_result_none(self) -> None:
        job = MagicMock(spec=OptimizationJob)
        report = OptimizationReport(
            job=job, results=(), best_result=None,
            total_evaluations=0, duration_seconds=0.0,
        )
        assert report.best_result is None
