"""Tests for OptimizationRunner — submit, get_result, list_jobs."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from crypto_trader.application.optimization.base import (
    OptimizationJob,
    OptimizationReport,
    OptimizationResult,
    ParameterSpace,
)
from crypto_trader.application.optimization.engine import Optimizer
from crypto_trader.application.optimization.runner import OptimizationRunner


@pytest.fixture
def mock_optimizer() -> AsyncMock:
    opt = AsyncMock(spec=Optimizer)
    opt.run = AsyncMock()
    return opt


@pytest.fixture
def runner(mock_optimizer: AsyncMock) -> OptimizationRunner:
    return OptimizationRunner(mock_optimizer)


@pytest.fixture
def sample_job() -> OptimizationJob:
    param = ParameterSpace("period", "int", 5, 50)
    return OptimizationJob(
        job_id="test-job-1",
        strategy_name="ma_cross",
        parameters=(param,),
        backtest_config=MagicMock(),
        objective="sharpe",
        method="grid",
    )


class TestSubmit:
    async def test_submit_returns_job_id(self, runner: OptimizationRunner, mock_optimizer: AsyncMock, sample_job: OptimizationJob) -> None:
        report = MagicMock(spec=OptimizationReport)
        mock_optimizer.run.return_value = report

        job_id = await runner.submit(sample_job)
        assert job_id == "test-job-1"

    async def test_submit_runs_optimization(self, runner: OptimizationRunner, mock_optimizer: AsyncMock, sample_job: OptimizationJob) -> None:
        report = MagicMock(spec=OptimizationReport)
        mock_optimizer.run.return_value = report

        await runner.submit(sample_job)
        mock_optimizer.run.assert_called_once_with(sample_job)

    async def test_submit_stores_result(self, runner: OptimizationRunner, mock_optimizer: AsyncMock, sample_job: OptimizationJob) -> None:
        report = MagicMock(spec=OptimizationReport)
        mock_optimizer.run.return_value = report

        await runner.submit(sample_job)
        assert runner.get_result("test-job-1") is report

    async def test_submit_twice(self, runner: OptimizationRunner, mock_optimizer: AsyncMock) -> None:
        p = ParameterSpace("p", "int", 1, 2)
        j1 = OptimizationJob(job_id="j1", strategy_name="t", parameters=(p,), backtest_config=MagicMock(), objective="sharpe", method="grid")
        j2 = OptimizationJob(job_id="j2", strategy_name="t", parameters=(p,), backtest_config=MagicMock(), objective="sharpe", method="grid")
        mock_optimizer.run.return_value = MagicMock(spec=OptimizationReport)

        id1 = await runner.submit(j1)
        id2 = await runner.submit(j2)
        assert id1 == "j1"
        assert id2 == "j2"
        assert mock_optimizer.run.call_count == 2


class TestGetResult:
    async def test_existing_result(self, runner: OptimizationRunner, mock_optimizer: AsyncMock, sample_job: OptimizationJob) -> None:
        report = MagicMock(spec=OptimizationReport)
        mock_optimizer.run.return_value = report
        await runner.submit(sample_job)

        assert runner.get_result("test-job-1") is report

    def test_nonexistent_result(self, runner: OptimizationRunner) -> None:
        assert runner.get_result("ghost") is None

    async def test_before_submit(self, runner: OptimizationRunner) -> None:
        assert runner.get_result("not-submitted") is None


class TestListJobs:
    async def test_list_all_jobs(self, runner: OptimizationRunner, mock_optimizer: AsyncMock) -> None:
        p = ParameterSpace("p", "int", 1, 2)
        j1 = OptimizationJob(job_id="a", strategy_name="t", parameters=(p,), backtest_config=MagicMock(), objective="sharpe", method="grid")
        j2 = OptimizationJob(job_id="b", strategy_name="t", parameters=(p,), backtest_config=MagicMock(), objective="sharpe", method="grid")
        mock_optimizer.run.return_value = MagicMock(spec=OptimizationReport)

        await runner.submit(j1)
        await runner.submit(j2)

        jobs = runner.list_jobs()
        assert len(jobs) == 2
        assert jobs[0].job_id == "a"
        assert jobs[1].job_id == "b"

    def test_empty_list(self, runner: OptimizationRunner) -> None:
        assert runner.list_jobs() == []


class TestRunAll:
    async def test_run_all_pending(self, runner: OptimizationRunner, mock_optimizer: AsyncMock) -> None:
        p = ParameterSpace("p", "int", 1, 2)
        j1 = OptimizationJob(job_id="a", strategy_name="t", parameters=(p,), backtest_config=MagicMock(), objective="sharpe", method="grid")
        j2 = OptimizationJob(job_id="b", strategy_name="t", parameters=(p,), backtest_config=MagicMock(), objective="sharpe", method="grid")
        mock_optimizer.run.return_value = MagicMock(spec=OptimizationReport)

        # Submit without running
        runner._jobs["a"] = j1
        runner._jobs["b"] = j2

        reports = await runner.run_all()
        assert len(reports) == 2
        assert mock_optimizer.run.call_count == 2

    async def test_run_all_skips_already_run(self, runner: OptimizationRunner, mock_optimizer: AsyncMock, sample_job: OptimizationJob) -> None:
        report = MagicMock(spec=OptimizationReport)
        mock_optimizer.run.return_value = report
        await runner.submit(sample_job)

        # Already has result, run_all should skip
        reports = await runner.run_all()
        assert len(reports) == 0
        mock_optimizer.run.assert_called_once()  # only called once from submit
