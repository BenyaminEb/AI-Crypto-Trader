"""Tests for Optimizer — grid_search, random_search, bayesian_search."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    PerformanceReport,
)
from crypto_trader.application.optimization.base import (
    OptimizationJob,
    OptimizationReport,
    ParameterSpace,
)
from crypto_trader.application.optimization.engine import Optimizer


# ── Helpers ────────────────────────────────────────────────────


def make_perf(
    sharpe: str = "1.5",
    total_return_pct: str = "5.0",
    max_drawdown_pct: str = "10.0",
) -> PerformanceReport:
    return PerformanceReport(
        total_return=Decimal("5000"),
        total_return_pct=Decimal(total_return_pct),
        annualized_return=Decimal("0.15"),
        max_drawdown=Decimal("1000"),
        max_drawdown_pct=Decimal(max_drawdown_pct),
        sharpe_ratio=Decimal(sharpe),
        sortino_ratio=Decimal("2.0"),
        win_rate=Decimal("0.6"),
        profit_factor=Decimal("2.0"),
        total_trades=10,
        winning_trades=6,
        losing_trades=4,
        avg_win=Decimal("500"),
        avg_loss=Decimal("250"),
        largest_win=Decimal("1000"),
        largest_loss=Decimal("500"),
        avg_holding_bars=Decimal("24"),
        commission_total=Decimal("50"),
        slippage_total=Decimal("50"),
        start_date=datetime.now(timezone.utc),
        end_date=datetime.now(timezone.utc),
        initial_capital=Decimal("100000"),
        final_equity=Decimal("105000"),
    )


def make_result(perf: PerformanceReport) -> BacktestResult:
    cfg = MagicMock(spec=BacktestConfig)
    return BacktestResult(
        config=cfg, trades=(), equity_curve=(), equity_timestamps=(),
        performance=perf, strategy_name="test", strategy_params={},
    )


@pytest.fixture
def mock_backtest_engine() -> AsyncMock:
    engine = AsyncMock()
    engine.run = AsyncMock()
    return engine


@pytest.fixture
def optimizer(mock_backtest_engine: AsyncMock) -> Optimizer:
    return Optimizer(mock_backtest_engine)


@pytest.fixture
def int_space() -> ParameterSpace:
    return ParameterSpace("period", "int", 5, 10, 5)


@pytest.fixture
def grid_job(int_space: ParameterSpace) -> OptimizationJob:
    return OptimizationJob(
        job_id="grid-test",
        strategy_name="test",
        parameters=(int_space,),
        backtest_config=MagicMock(spec=BacktestConfig),
        objective="sharpe",
        method="grid",
    )


class TestGridSearch:
    async def test_exhaustive_search(self, optimizer: Optimizer, grid_job: OptimizationJob, mock_backtest_engine: AsyncMock) -> None:
        """Grid search explores every combination."""
        # Map period → sharpe ratio for deterministic results
        sharpe_map = {5: "1.0", 10: "2.0"}

        async def side_effect(config, strategy_name, params):
            p = params.get("period", 5)
            return make_result(make_perf(sharpe=sharpe_map[p]))

        mock_backtest_engine.run.side_effect = side_effect

        report = await optimizer.run(grid_job)
        assert isinstance(report, OptimizationReport)
        assert report.total_evaluations == 2  # period=5, period=10
        assert len(report.results) == 2

    async def test_best_result_highest_objective(self, optimizer: Optimizer, grid_job: OptimizationJob, mock_backtest_engine: AsyncMock) -> None:
        """Best result has highest objective value."""
        async def side_effect(config, strategy_name, params):
            p = params.get("period", 5)
            sharpe = "1.5" if p == 5 else "2.5"
            return make_result(make_perf(sharpe=sharpe))
        mock_backtest_engine.run.side_effect = side_effect

        report = await optimizer.run(grid_job)
        assert report.best_result is not None
        assert report.best_result.parameters["period"] == 10
        assert report.best_result.objective_value == Decimal("2.5")

    async def test_report_structure(self, optimizer: Optimizer, grid_job: OptimizationJob, mock_backtest_engine: AsyncMock) -> None:
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(grid_job)
        assert report.job is grid_job
        assert report.duration_seconds >= 0
        assert isinstance(report.completed_at, datetime)

    async def test_unknown_method(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        job = OptimizationJob(
            job_id="bad", strategy_name="t", parameters=(),
            backtest_config=MagicMock(), objective="sharpe", method="unknown",
        )
        with pytest.raises(ValueError, match="Unknown optimization method"):
            await optimizer.run(job)


class TestRandomSearch:
    async def test_limited_iterations(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        param = ParameterSpace("period", "int", 1, 100)
        job = OptimizationJob(
            job_id="random-test", strategy_name="t", parameters=(param,),
            backtest_config=MagicMock(), objective="sharpe", method="random",
            max_iterations=5,
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        assert report.total_evaluations == 5
        assert len(report.results) == 5

    async def test_default_max_iterations(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        param = ParameterSpace("period", "int", 1, 100)
        job = OptimizationJob(
            job_id="random-test", strategy_name="t", parameters=(param,),
            backtest_config=MagicMock(), objective="sharpe", method="random",
            max_iterations=0,  # defaults to 100
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        assert report.total_evaluations == 100

    async def test_results_have_iteration_number(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        param = ParameterSpace("period", "int", 1, 100)
        job = OptimizationJob(
            job_id="r2", strategy_name="t", parameters=(param,),
            backtest_config=MagicMock(), objective="sharpe", method="random",
            max_iterations=3,
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        for r in report.results:
            assert 1 <= r.iteration <= 3


class TestBayesianSearch:
    async def test_falls_back_to_random(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        param = ParameterSpace("period", "int", 1, 100)
        job = OptimizationJob(
            job_id="bayes-test", strategy_name="t", parameters=(param,),
            backtest_config=MagicMock(), objective="sharpe", method="bayesian",
            max_iterations=30,
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        # 20 initial samples + 10 remaining = 30
        assert report.total_evaluations == 30

    async def test_bayesian_with_zero_params(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        """No parameter spaces — only 1 empty combo from expand_random."""
        job = OptimizationJob(
            job_id="bayes-zero", strategy_name="t", parameters=(),
            backtest_config=MagicMock(), objective="sharpe", method="bayesian",
            max_iterations=20,
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        # expand_random((), 20) returns [{}] — only 1 combo
        assert report.total_evaluations == 1

    async def test_bayesian_small_iterations(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        """Fewer iterations than initial sample cap."""
        param = ParameterSpace("period", "int", 1, 100)
        job = OptimizationJob(
            job_id="bayes-small", strategy_name="t", parameters=(param,),
            backtest_config=MagicMock(), objective="sharpe", method="bayesian",
            max_iterations=5,
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        # init_samples = min(20, 5) = 5
        assert report.total_evaluations == 5


class TestEdgeCases:
    async def test_no_parameters(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        job = OptimizationJob(
            job_id="empty", strategy_name="t", parameters=(),
            backtest_config=MagicMock(), objective="sharpe", method="grid",
        )
        mock_backtest_engine.run.return_value = make_result(make_perf())

        report = await optimizer.run(job)
        assert report.total_evaluations == 1  # expand_grid(()) returns [{}]

    async def test_negative_objective_best_selection(self, optimizer: Optimizer, mock_backtest_engine: AsyncMock) -> None:
        """Best selection works with negative objective values."""
        param = ParameterSpace("period", "int", 5, 5)
        job = OptimizationJob(
            job_id="neg", strategy_name="t", parameters=(param,),
            backtest_config=MagicMock(), objective="max_drawdown", method="grid",
        )
        # max_drawdown_pct=10 → objective=-10
        mock_backtest_engine.run.return_value = make_result(make_perf(max_drawdown_pct="10.0"))
        report = await optimizer.run(job)
        assert report.best_result is not None
        assert report.best_result.objective_value == Decimal("-10")
