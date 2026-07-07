"""Tests for stress_runner module — StressRunner, StressReport."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.application.system_validation.stress_runner import (
    StressReport,
    StressRunner,
)


PATCH_TARGET = "crypto_trader.application.system_validation.test_datasets.deterministic_ohlcv"


class TestStressReport:
    """Test StressReport dataclass."""

    def test_default_values(self):
        r = StressReport(scenario="test")
        assert r.scenario == "test"
        assert r.symbols_count == 0
        assert r.duration_seconds == 0.0
        assert r.operations_per_sec == 0.0
        assert r.total_operations == 0
        assert r.avg_latency_ms == 0.0
        assert r.p95_latency_ms == 0.0
        assert r.p99_latency_ms == 0.0
        assert r.errors == 0
        assert r.success is True
        assert r.metrics == {}

    def test_to_dict_empty(self):
        r = StressReport(scenario="empty")
        d = r.to_dict()
        assert d["scenario"] == "empty"
        assert d["symbols"] == 0
        assert d["duration_sec"] == 0.0
        assert d["ops_per_sec"] == 0.0
        assert d["total_ops"] == 0
        assert d["avg_latency_ms"] == 0.0
        assert d["p95_latency_ms"] == 0.0
        assert d["p99_latency_ms"] == 0.0
        assert d["errors"] == 0
        assert d["success"] is True

    def test_to_dict_full(self):
        r = StressReport(
            scenario="stress_100",
            symbols_count=100,
            duration_seconds=5.5,
            operations_per_sec=18.18,
            total_operations=100,
            avg_latency_ms=12.345,
            p95_latency_ms=25.0,
            p99_latency_ms=50.0,
            errors=2,
            success=False,
            metrics={"cpu": 45.0, "mem": 256.0},
        )
        d = r.to_dict()
        assert d["scenario"] == "stress_100"
        assert d["symbols"] == 100
        assert d["duration_sec"] == 5.5
        assert d["ops_per_sec"] == 18.18
        assert d["total_ops"] == 100
        assert d["avg_latency_ms"] == 12.345
        assert d["p95_latency_ms"] == 25.0
        assert d["p99_latency_ms"] == 50.0
        assert d["errors"] == 2
        assert d["success"] is False

    def test_to_dict_keys(self):
        r = StressReport(scenario="x")
        keys = set(r.to_dict().keys())
        expected = {
            "scenario", "symbols", "duration_sec", "ops_per_sec",
            "total_ops", "avg_latency_ms", "p95_latency_ms",
            "p99_latency_ms", "errors", "success",
        }
        assert keys == expected


class TestStressRunner:
    """Test StressRunner initialization and stress tests."""

    @pytest.fixture
    def mock_indicator(self):
        engine = AsyncMock()
        engine.calculate = AsyncMock(
            return_value=MagicMock(current_value=42.0)
        )
        return engine

    @pytest.fixture
    def mock_strategy(self):
        return AsyncMock()

    @pytest.fixture
    def mock_paper_trading(self):
        return AsyncMock()

    @pytest.fixture
    def runner(self, mock_indicator, mock_strategy, mock_paper_trading):
        return StressRunner(
            indicator_engine=mock_indicator,
            strategy_engine=mock_strategy,
            paper_trading=mock_paper_trading,
        )

    # ── __init__ ─────────────────────────────────────────────

    def test_init_stores_indicator_engine(self, mock_indicator, mock_strategy, mock_paper_trading):
        r = StressRunner(
            indicator_engine=mock_indicator,
            strategy_engine=mock_strategy,
            paper_trading=mock_paper_trading,
        )
        assert r._indicator_engine is mock_indicator
        assert r._strategy_engine is mock_strategy
        assert r._paper_trading is mock_paper_trading

    def test_init_defaults_none(self):
        r = StressRunner()
        assert r._indicator_engine is None
        assert r._strategy_engine is None
        assert r._paper_trading is None

    def test_init_partial_params(self, mock_indicator):
        r = StressRunner(indicator_engine=mock_indicator)
        assert r._indicator_engine is mock_indicator
        assert r._strategy_engine is None
        assert r._paper_trading is None

    def test_stress_levels_constant(self):
        assert StressRunner.STRESS_LEVELS == [10, 50, 100, 250, 500, 1000]

    # ── _run_stress_level ────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_stress_level_returns_stress_report(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(10)
        assert isinstance(report, StressReport)
        assert report.symbols_count == 10

    @pytest.mark.asyncio
    async def test_run_stress_level_scenario_name(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(50)
        assert report.scenario == "indicator_stress_50"

    @pytest.mark.asyncio
    async def test_run_stress_level_with_engine_calls_calculate(self, runner, mock_indicator):
        with patch(PATCH_TARGET, return_value=()):
            await runner._run_stress_level(3)
        assert mock_indicator.calculate.await_count == 3

    @pytest.mark.asyncio
    async def test_run_stress_level_zero_symbols(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(0)
        assert report.symbols_count == 0
        assert report.total_operations == 0
        assert report.success is True

    @pytest.mark.asyncio
    async def test_run_stress_level_count_one(self, runner, mock_indicator):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(1)
        assert report.symbols_count == 1
        assert mock_indicator.calculate.await_count == 1
        assert report.total_operations == 1

    @pytest.mark.asyncio
    async def test_run_stress_level_large_count(self, runner, mock_indicator):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(100)
        assert report.symbols_count == 100
        assert mock_indicator.calculate.await_count == 100
        assert report.total_operations == 100

    @pytest.mark.asyncio
    async def test_run_stress_level_latency_metrics(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(10)
        assert report.avg_latency_ms >= 0
        assert report.p95_latency_ms >= 0
        assert report.p99_latency_ms >= 0

    @pytest.mark.asyncio
    async def test_run_stress_level_errors_set(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(10)
        assert report.errors == 0
        assert report.success is True

    @pytest.mark.asyncio
    async def test_run_stress_level_no_indicator_engine(self):
        r = StressRunner()
        with patch(PATCH_TARGET, return_value=()):
            report = await r._run_stress_level(10)
        assert report.total_operations == 0
        assert report.success is True

    @pytest.mark.asyncio
    async def test_run_stress_level_engine_errors_counted(self):
        failing = AsyncMock()
        failing.calculate = AsyncMock(side_effect=RuntimeError("fail"))
        r = StressRunner(indicator_engine=failing)
        with patch(PATCH_TARGET, return_value=()):
            report = await r._run_stress_level(5)
        assert report.errors == 5
        assert report.success is False
        assert report.total_operations == 0

    @pytest.mark.asyncio
    async def test_run_stress_level_negative_count(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(-1)
        assert report.symbols_count == -1
        assert report.total_operations == 0

    # ── run_all ──────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_all_returns_list_of_reports(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            results = await runner.run_all()
        assert isinstance(results, list)
        assert len(results) == len(StressRunner.STRESS_LEVELS)
        for report in results:
            assert isinstance(report, StressReport)

    @pytest.mark.asyncio
    async def test_run_all_reports_have_levels_in_order(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            results = await runner.run_all()
        for i, report in enumerate(results):
            assert report.symbols_count == StressRunner.STRESS_LEVELS[i]

    @pytest.mark.asyncio
    async def test_run_all_scenario_names(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            results = await runner.run_all()
        for report in results:
            assert report.scenario == f"indicator_stress_{report.symbols_count}"

    @pytest.mark.asyncio
    async def test_run_all_all_reports_have_metrics(self, runner):
        with patch(PATCH_TARGET, return_value=()):
            results = await runner.run_all()
        for report in results:
            assert report.duration_seconds >= 0
            assert report.total_operations >= 0
            assert report.operations_per_sec >= 0
            assert isinstance(report.success, bool)

    @pytest.mark.asyncio
    async def test_run_all_no_engines(self):
        r = StressRunner()
        with patch(PATCH_TARGET, return_value=()):
            results = await r.run_all()
        assert len(results) == 6
        for report in results:
            assert report.total_operations == 0
            assert report.success is True

    # ── Edge cases ───────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_stress_level_very_large_count(self, runner, mock_indicator):
        """Very large count (1000) does not crash and produces valid report."""
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(1000)
        assert mock_indicator.calculate.await_count == 1000
        assert report.total_operations == 1000
        assert report.errors == 0

    @pytest.mark.asyncio
    async def test_run_all_without_indicator_still_produces_reports(self):
        """Without engines still returns all stress level reports."""
        r = StressRunner(None, None, None)
        with patch(PATCH_TARGET, return_value=()):
            results = await r.run_all()
        assert len(results) == 6
        for report in results:
            assert report.total_operations == 0

    @pytest.mark.asyncio
    async def test_latency_percentile_ordering(self, runner):
        """p50 <= p95 <= p99."""
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._run_stress_level(50)
        if report.avg_latency_ms > 0:
            assert report.avg_latency_ms <= report.p95_latency_ms
            assert report.p95_latency_ms <= report.p99_latency_ms
