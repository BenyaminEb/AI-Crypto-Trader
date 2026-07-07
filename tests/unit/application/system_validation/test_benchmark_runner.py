"""Tests for benchmark_runner module — BenchmarkRunner, BenchmarkReport."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.application.system_validation.benchmark_runner import (
    BenchmarkReport,
    BenchmarkRunner,
)


PATCH_TARGET = "crypto_trader.application.system_validation.test_datasets.deterministic_ohlcv"


class TestBenchmarkReport:
    """Test BenchmarkReport dataclass."""

    def test_default_values(self):
        r = BenchmarkReport(component="test")
        assert r.component == "test"
        assert r.operation == ""
        assert r.trials == 0
        assert r.avg_time_ms == 0.0
        assert r.min_time_ms == 0.0
        assert r.max_time_ms == 0.0
        assert r.p95_time_ms == 0.0
        assert r.items_per_sec == 0.0
        assert r.details == {}

    def test_to_dict_keys(self):
        r = BenchmarkReport(component="IndicatorEngine")
        keys = set(r.to_dict().keys())
        expected = {
            "component", "operation", "trials", "avg_time_ms",
            "min_time_ms", "max_time_ms", "p95_time_ms", "items_per_sec",
        }
        assert keys == expected

    def test_to_dict_with_values(self):
        r = BenchmarkReport(
            component="StrategyEngine",
            operation="8 strategies",
            trials=8,
            avg_time_ms=15.5,
            min_time_ms=5.2,
            max_time_ms=45.8,
            p95_time_ms=40.1,
            items_per_sec=125.67,
        )
        d = r.to_dict()
        assert d["component"] == "StrategyEngine"
        assert d["operation"] == "8 strategies"
        assert d["trials"] == 8
        assert d["avg_time_ms"] == 15.5
        assert d["min_time_ms"] == 5.2
        assert d["max_time_ms"] == 45.8
        assert d["p95_time_ms"] == 40.1
        assert d["items_per_sec"] == 125.67

    def test_to_dict_rounding(self):
        r = BenchmarkReport(
            component="X",
            avg_time_ms=12.345678,
            items_per_sec=99.999,
        )
        d = r.to_dict()
        assert d["avg_time_ms"] == 12.3457
        assert d["items_per_sec"] == 100.0

    def test_to_dict_min_max_avg_relationship(self):
        """avg should be between min and max when there are trials."""
        r = BenchmarkReport(
            component="Y",
            trials=5,
            avg_time_ms=10.0,
            min_time_ms=5.0,
            max_time_ms=15.0,
        )
        d = r.to_dict()
        assert d["min_time_ms"] <= d["avg_time_ms"] <= d["max_time_ms"]


class TestBenchmarkRunner:
    """Test BenchmarkRunner."""

    @pytest.fixture
    def mock_indicator_engine(self):
        eng = MagicMock()
        eng.list_indicators = MagicMock(
            return_value=["sma", "ema", "rsi", "macd"]
        )
        eng.calculate = AsyncMock(
            return_value=MagicMock(current_value=42.0)
        )
        return eng

    @pytest.fixture
    def mock_strategy_engine(self):
        eng = MagicMock()
        eng.list_strategies = MagicMock(
            return_value=["ema_cross", "rsi_reversal", "macd_cross"]
        )
        eng.evaluate = AsyncMock(return_value=MagicMock())
        return eng

    @pytest.fixture
    def mock_risk_engine(self):
        eng = AsyncMock()
        eng.validate_signal = AsyncMock(return_value=MagicMock())
        return eng

    @pytest.fixture
    def mock_portfolio_engine(self):
        eng = AsyncMock()
        eng.aggregate_metrics = AsyncMock(return_value={})
        return eng

    @pytest.fixture
    def mock_backtest_engine(self):
        eng = AsyncMock()
        eng.run = AsyncMock(return_value=MagicMock())
        return eng

    @pytest.fixture
    def mock_optimizer(self):
        eng = AsyncMock()
        eng.run = AsyncMock(return_value=MagicMock())
        return eng

    @pytest.fixture
    def full_runner(self, mock_indicator_engine, mock_strategy_engine,
                    mock_risk_engine, mock_portfolio_engine,
                    mock_backtest_engine, mock_optimizer):
        return BenchmarkRunner(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            backtest_engine=mock_backtest_engine,
            optimizer=mock_optimizer,
        )

    # ── __init__ ─────────────────────────────────────────────

    def test_init_stores_params(self, mock_indicator_engine, mock_strategy_engine,
                                 mock_risk_engine, mock_portfolio_engine,
                                 mock_backtest_engine, mock_optimizer):
        r = BenchmarkRunner(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            backtest_engine=mock_backtest_engine,
            optimizer=mock_optimizer,
        )
        assert r._indicator is mock_indicator_engine
        assert r._strategy is mock_strategy_engine
        assert r._risk is mock_risk_engine
        assert r._portfolio is mock_portfolio_engine
        assert r._backtest is mock_backtest_engine
        assert r._optimizer is mock_optimizer

    def test_init_defaults_none(self):
        r = BenchmarkRunner()
        assert r._indicator is None
        assert r._strategy is None
        assert r._risk is None
        assert r._portfolio is None
        assert r._backtest is None
        assert r._optimizer is None

    def test_init_partial(self, mock_indicator_engine):
        r = BenchmarkRunner(indicator_engine=mock_indicator_engine)
        assert r._indicator is mock_indicator_engine
        assert r._strategy is None

    # ── run_all ──────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_all_returns_list_of_reports(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            reports = await full_runner.run_all()
        assert isinstance(reports, list)
        assert len(reports) == 6  # 6 components
        for r in reports:
            assert isinstance(r, BenchmarkReport)

    @pytest.mark.asyncio
    async def test_run_all_components_present(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            reports = await full_runner.run_all()
        components = {r.component for r in reports}
        expected = {
            "IndicatorEngine", "StrategyEngine", "RiskEngine",
            "PortfolioEngine", "BacktestEngine", "Optimizer",
        }
        assert components == expected

    @pytest.mark.asyncio
    async def test_run_all_only_indicator_engine(self, mock_indicator_engine):
        r = BenchmarkRunner(indicator_engine=mock_indicator_engine)
        with patch(PATCH_TARGET, return_value=()):
            reports = await r.run_all()
        assert len(reports) == 1
        assert reports[0].component == "IndicatorEngine"

    @pytest.mark.asyncio
    async def test_run_all_no_engines(self):
        r = BenchmarkRunner()
        reports = await r.run_all()
        assert reports == []

    @pytest.mark.asyncio
    async def test_run_all_only_strategy_risk_portfolio(self, mock_strategy_engine,
                                                         mock_risk_engine, mock_portfolio_engine):
        r = BenchmarkRunner(
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
        )
        with patch(PATCH_TARGET, return_value=()):
            reports = await r.run_all()
        assert len(reports) == 3

    @pytest.mark.asyncio
    async def test_run_all_backtest_only(self, mock_backtest_engine):
        r = BenchmarkRunner(backtest_engine=mock_backtest_engine)
        reports = await r.run_all()
        assert len(reports) == 1
        assert reports[0].component == "BacktestEngine"

    @pytest.mark.asyncio
    async def test_run_all_optimizer_only(self, mock_optimizer):
        r = BenchmarkRunner(optimizer=mock_optimizer)
        reports = await r.run_all()
        assert len(reports) == 1
        assert reports[0].component == "Optimizer"

    # ── Benchmark report structure ───────────────────────────

    @pytest.mark.asyncio
    async def test_each_report_has_operation_and_trials(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            reports = await full_runner.run_all()
        for report in reports:
            assert report.operation != ""
            assert report.trials > 0
            assert report.avg_time_ms >= 0
            assert report.min_time_ms >= 0
            assert report.max_time_ms >= 0

    @pytest.mark.asyncio
    async def test_report_min_lte_avg_lte_max(self, full_runner):
        """For multi-trial benchmarks, min <= avg <= max."""
        with patch(PATCH_TARGET, return_value=()):
            reports = await full_runner.run_all()
        for report in reports:
            if report.trials > 1:
                assert report.min_time_ms <= report.avg_time_ms
                assert report.avg_time_ms <= report.max_time_ms

    # ── _benchmark_indicators ────────────────────────────────

    @pytest.mark.asyncio
    async def test_benchmark_indicators_component(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await full_runner._benchmark_indicators()
        assert report.component == "IndicatorEngine"

    @pytest.mark.asyncio
    async def test_benchmark_indicators_calls_list(self, full_runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            await full_runner._benchmark_indicators()
        mock_indicator_engine.list_indicators.assert_called_once()

    @pytest.mark.asyncio
    async def test_benchmark_indicators_calls_calculate_per_indicator(self, full_runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            await full_runner._benchmark_indicators()
        assert mock_indicator_engine.calculate.await_count == 4

    @pytest.mark.asyncio
    async def test_benchmark_indicators_operation_string(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await full_runner._benchmark_indicators()
        assert "indicators" in report.operation
        assert "4" in report.operation

    @pytest.mark.asyncio
    async def test_benchmark_indicators_empty_list(self):
        eng = MagicMock()
        eng.list_indicators = MagicMock(return_value=[])
        eng.calculate = AsyncMock()
        r = BenchmarkRunner(indicator_engine=eng)
        with patch(PATCH_TARGET, return_value=()):
            report = await r._benchmark_indicators()
        assert report.trials == 0
        assert report.avg_time_ms == 0.0
        assert report.min_time_ms == 0.0
        assert report.max_time_ms == 0.0

    # ── _benchmark_strategies ────────────────────────────────

    @pytest.mark.asyncio
    async def test_benchmark_strategies_component(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await full_runner._benchmark_strategies()
        assert report.component == "StrategyEngine"

    @pytest.mark.asyncio
    async def test_benchmark_strategies_calls_list(self, full_runner, mock_strategy_engine):
        with patch(PATCH_TARGET, return_value=()):
            await full_runner._benchmark_strategies()
        mock_strategy_engine.list_strategies.assert_called_once()

    @pytest.mark.asyncio
    async def test_benchmark_strategies_calls_evaluate_per_strategy(self, full_runner, mock_strategy_engine):
        with patch(PATCH_TARGET, return_value=()):
            await full_runner._benchmark_strategies()
        assert mock_strategy_engine.evaluate.await_count == 3

    @pytest.mark.asyncio
    async def test_benchmark_strategies_operation_string(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            report = await full_runner._benchmark_strategies()
        assert "strategies" in report.operation
        assert "3" in report.operation

    @pytest.mark.asyncio
    async def test_benchmark_strategies_empty_list(self):
        eng = MagicMock()
        eng.list_strategies = MagicMock(return_value=[])
        eng.evaluate = AsyncMock()
        r = BenchmarkRunner(strategy_engine=eng)
        with patch(PATCH_TARGET, return_value=()):
            report = await r._benchmark_strategies()
        assert report.trials == 0
        assert report.avg_time_ms == 0.0

    # ── _benchmark_risk ──────────────────────────────────────

    @pytest.mark.asyncio
    async def test_benchmark_risk_component(self, full_runner):
        report = await full_runner._benchmark_risk()
        assert report.component == "RiskEngine"

    @pytest.mark.asyncio
    async def test_benchmark_risk_trials(self, full_runner):
        report = await full_runner._benchmark_risk()
        assert report.trials == 10

    @pytest.mark.asyncio
    async def test_benchmark_risk_calls_validate_signal(self, full_runner, mock_risk_engine):
        await full_runner._benchmark_risk()
        assert mock_risk_engine.validate_signal.await_count == 10

    @pytest.mark.asyncio
    async def test_benchmark_risk_operation_string(self, full_runner):
        report = await full_runner._benchmark_risk()
        assert "validate" in report.operation.lower()

    # ── _benchmark_portfolio ─────────────────────────────────

    @pytest.mark.asyncio
    async def test_benchmark_portfolio_component(self, full_runner):
        report = await full_runner._benchmark_portfolio()
        assert report.component == "PortfolioEngine"

    @pytest.mark.asyncio
    async def test_benchmark_portfolio_trials(self, full_runner):
        report = await full_runner._benchmark_portfolio()
        assert report.trials == 10

    @pytest.mark.asyncio
    async def test_benchmark_portfolio_calls_aggregate(self, full_runner, mock_portfolio_engine):
        await full_runner._benchmark_portfolio()
        assert mock_portfolio_engine.aggregate_metrics.await_count == 10

    # ── _benchmark_backtest ──────────────────────────────────

    @pytest.mark.asyncio
    async def test_benchmark_backtest_component(self, full_runner):
        report = await full_runner._benchmark_backtest()
        assert report.component == "BacktestEngine"

    @pytest.mark.asyncio
    async def test_benchmark_backtest_trials(self, full_runner):
        report = await full_runner._benchmark_backtest()
        assert report.trials == 3

    @pytest.mark.asyncio
    async def test_benchmark_backtest_calls_run(self, full_runner, mock_backtest_engine):
        await full_runner._benchmark_backtest()
        assert mock_backtest_engine.run.await_count == 3

    @pytest.mark.asyncio
    async def test_benchmark_backtest_operation_contains_month(self, full_runner):
        report = await full_runner._benchmark_backtest()
        assert "1 month" in report.operation or "1h" in report.operation

    # ── _benchmark_optimization ──────────────────────────────

    @pytest.mark.asyncio
    async def test_benchmark_optimization_component(self, full_runner):
        report = await full_runner._benchmark_optimization()
        assert report.component == "Optimizer"

    @pytest.mark.asyncio
    async def test_benchmark_optimization_trials(self, full_runner):
        report = await full_runner._benchmark_optimization()
        assert report.trials == 3

    @pytest.mark.asyncio
    async def test_benchmark_optimization_calls_run(self, full_runner, mock_optimizer):
        await full_runner._benchmark_optimization()
        assert mock_optimizer.run.await_count == 3

    @pytest.mark.asyncio
    async def test_benchmark_optimization_operation_contains_grid(self, full_runner):
        report = await full_runner._benchmark_optimization()
        assert "grid" in report.operation.lower()

    # ── Edge cases ───────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_no_components_returns_empty_list(self):
        r = BenchmarkRunner()
        reports = await r.run_all()
        assert reports == []

    @pytest.mark.asyncio
    async def test_benchmark_with_no_data_returns_zero_trials(self):
        """Engine with no indicators/strategies returns report with zero trials."""
        ind = MagicMock()
        ind.list_indicators = MagicMock(return_value=[])
        ind.calculate = AsyncMock()

        strat = MagicMock()
        strat.list_strategies = MagicMock(return_value=[])
        strat.evaluate = AsyncMock()

        r = BenchmarkRunner(indicator_engine=ind, strategy_engine=strat)
        with patch(PATCH_TARGET, return_value=()):
            reports = await r.run_all()
        for report in reports:
            assert report.trials == 0
            assert report.avg_time_ms == 0.0

    @pytest.mark.asyncio
    async def test_no_duplicate_components(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            reports = await full_runner.run_all()
        comps = [r.component for r in reports]
        assert len(comps) == len(set(comps))

    @pytest.mark.asyncio
    async def test_all_reports_have_unique_operations(self, full_runner):
        with patch(PATCH_TARGET, return_value=()):
            reports = await full_runner.run_all()
        ops = [r.operation for r in reports]
        assert len(ops) == len(set(ops))

    @pytest.mark.asyncio
    async def test_benchmark_indicator_engine_error_propagates(self):
        """Source code does not catch per-indicator errors — error propagates."""
        bad_eng = MagicMock()
        bad_eng.list_indicators = MagicMock(return_value=["sma"])
        bad_eng.calculate = AsyncMock(side_effect=RuntimeError("crash"))

        r = BenchmarkRunner(indicator_engine=bad_eng)
        with patch(PATCH_TARGET, return_value=()):
            with pytest.raises(RuntimeError, match="crash"):
                await r.run_all()
