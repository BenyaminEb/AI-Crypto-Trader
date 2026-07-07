"""Tests for WalkForwardEngine — analyze() and compute_overfitting()."""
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
    OptimizationResult,
    ParameterSpace,
)
from crypto_trader.application.optimization.engine import Optimizer
from crypto_trader.application.walkforward.base import (
    WalkForwardReport,
    WalkForwardResult,
    WalkForwardWindow,
)
from crypto_trader.application.walkforward.engine import WalkForwardEngine
from crypto_trader.application.walkforward.window import WindowGenerator


# ── Helpers ────────────────────────────────────────────────────


def make_perf(
    sharpe: str = "1.5",
    total_return_pct: str = "5.0",
) -> PerformanceReport:
    return PerformanceReport(
        total_return=Decimal("5000"),
        total_return_pct=Decimal(total_return_pct),
        annualized_return=Decimal("0.15"),
        max_drawdown=Decimal("1000"),
        max_drawdown_pct=Decimal("10.0"),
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


def make_backtest_result(perf: PerformanceReport) -> BacktestResult:
    cfg = MagicMock(spec=BacktestConfig)
    return BacktestResult(
        config=cfg, trades=(), equity_curve=(), equity_timestamps=(),
        performance=perf, strategy_name="test", strategy_params={},
    )


def make_opt_result(parameters: dict, objective_value: str = "1.5", perf: PerformanceReport | None = None) -> OptimizationResult:
    return OptimizationResult(
        parameters=parameters,
        objective_value=Decimal(objective_value),
        performance=perf or make_perf(),
        iteration=1,
    )


def make_opt_report(results: list[OptimizationResult]) -> OptimizationReport:
    return OptimizationReport(
        job=MagicMock(spec=OptimizationJob),
        results=tuple(results),
        best_result=results[0] if results else None,
        total_evaluations=len(results),
        duration_seconds=0.1,
    )


def make_window(idx: int = 0) -> WalkForwardWindow:
    return WalkForwardWindow(
        train_start=datetime(2024, 1, 1, tzinfo=timezone.utc),
        train_end=datetime(2024, 4, 1, tzinfo=timezone.utc),
        test_start=datetime(2024, 4, 1, tzinfo=timezone.utc),
        test_end=datetime(2024, 5, 1, tzinfo=timezone.utc),
        window_index=idx,
        train_bars=500,
        test_bars=150,
    )


# ── Fixtures ───────────────────────────────────────────────────


@pytest.fixture
def mock_backtest_engine() -> AsyncMock:
    engine = AsyncMock()
    engine.run = AsyncMock()
    return engine


@pytest.fixture
def mock_optimizer() -> AsyncMock:
    opt = AsyncMock(spec=Optimizer)
    opt.run = AsyncMock()
    return opt


@pytest.fixture
def engine(mock_backtest_engine: AsyncMock, mock_optimizer: AsyncMock) -> WalkForwardEngine:
    return WalkForwardEngine(mock_backtest_engine, mock_optimizer)


@pytest.fixture
def base_config() -> BacktestConfig:
    return BacktestConfig(
        start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2024, 12, 31, tzinfo=timezone.utc),
    )


@pytest.fixture
def param_spaces() -> tuple[ParameterSpace, ...]:
    return (ParameterSpace("period", "int", 5, 50),)


# ── Tests ──────────────────────────────────────────────────────


class TestAnalyze:
    async def test_analyze_creates_windows_and_runs_optimization(
        self, engine: WalkForwardEngine, mock_backtest_engine: AsyncMock,
        mock_optimizer: AsyncMock, base_config: BacktestConfig,
        param_spaces: tuple[ParameterSpace, ...],
    ) -> None:
        """Happy path: windows generated, optimization + backtest per window."""
        perf = make_perf(sharpe="1.5")
        bt_result = make_backtest_result(perf)
        mock_backtest_engine.run.return_value = bt_result

        opt_result = make_opt_result({"period": 20}, "2.0", perf)
        mock_optimizer.run.return_value = make_opt_report([opt_result])

        report = await engine.analyze(
            strategy_name="test",
            base_params={"period": 10},
            parameter_spaces=param_spaces,
            config=base_config,
            objective="sharpe",
            train_duration_days=90,
            test_duration_days=30,
            step_days=90,
        )

        assert isinstance(report, WalkForwardReport)
        assert len(report.windows) >= 1
        assert len(report.train_windows) >= 1
        assert report.strategy_name == "test"

    async def test_best_params_merged_with_base(
        self, engine: WalkForwardEngine, mock_backtest_engine: AsyncMock,
        mock_optimizer: AsyncMock, base_config: BacktestConfig,
        param_spaces: tuple[ParameterSpace, ...],
    ) -> None:
        """Optimal params from optimization are merged with base params."""
        perf = make_perf(sharpe="1.5")
        mock_backtest_engine.run.return_value = make_backtest_result(perf)

        opt_result = make_opt_result({"period": 20, "threshold": Decimal("0.5")}, "2.0", perf)
        mock_optimizer.run.return_value = make_opt_report([opt_result])

        report = await engine.analyze(
            strategy_name="test",
            base_params={"period": 10, "mode": "fast"},
            parameter_spaces=param_spaces,
            config=base_config,
            objective="sharpe",
            train_duration_days=90,
            test_duration_days=30,
            step_days=90,
        )

        wf_result = report.windows[0]
        # base param present, optimal overrides period
        assert wf_result.optimal_params["mode"] == "fast"
        assert wf_result.optimal_params["period"] == 20
        assert wf_result.optimal_params["threshold"] == Decimal("0.5")

    async def test_no_best_result_falls_to_base_params(
        self, engine: WalkForwardEngine, mock_backtest_engine: AsyncMock,
        mock_optimizer: AsyncMock, base_config: BacktestConfig,
        param_spaces: tuple[ParameterSpace, ...],
    ) -> None:
        """When optimization returns no best_result, base params used."""
        perf = make_perf()
        mock_backtest_engine.run.return_value = make_backtest_result(perf)

        empty_report = make_opt_report([])
        empty_report = OptimizationReport(
            job=MagicMock(spec=OptimizationJob),
            results=(),
            best_result=None,
            total_evaluations=0,
            duration_seconds=0.1,
        )
        mock_optimizer.run.return_value = empty_report

        report = await engine.analyze(
            strategy_name="test",
            base_params={"period": 10},
            parameter_spaces=param_spaces,
            config=base_config,
            objective="sharpe",
            train_duration_days=90,
            test_duration_days=30,
            step_days=90,
        )

        assert report.windows[0].optimal_params["period"] == 10

    async def test_no_windows_raises(
        self, engine: WalkForwardEngine, mock_backtest_engine: AsyncMock,
        mock_optimizer: AsyncMock,
    ) -> None:
        """Insufficient data for even one window raises ValueError."""
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )

        with pytest.raises(ValueError, match="No windows fit"):
            await engine.analyze(
                strategy_name="test",
                base_params={},
                parameter_spaces=(),
                config=config,
                train_duration_days=90,
                test_duration_days=30,
                step_days=30,
            )

    async def test_single_window(
        self, engine: WalkForwardEngine, mock_backtest_engine: AsyncMock,
        mock_optimizer: AsyncMock,
    ) -> None:
        """Analyze works with exactly one window."""
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 4, 30, tzinfo=timezone.utc),  # ~120d
        )
        perf = make_perf()
        mock_backtest_engine.run.return_value = make_backtest_result(perf)
        opt_result = make_opt_result({"period": 20}, "2.0", perf)
        mock_optimizer.run.return_value = make_opt_report([opt_result])

        report = await engine.analyze(
            strategy_name="test",
            base_params={},
            parameter_spaces=(ParameterSpace("period", "int", 5, 50),),
            config=config,
            objective="sharpe",
            train_duration_days=60,
            test_duration_days=30,
            step_days=90,
        )

        assert len(report.windows) == 1

    async def test_performance_dicts_populated(
        self, engine: WalkForwardEngine, mock_backtest_engine: AsyncMock,
        mock_optimizer: AsyncMock, base_config: BacktestConfig,
        param_spaces: tuple[ParameterSpace, ...],
    ) -> None:
        """Train/test performance dicts contain expected keys."""
        perf = make_perf(sharpe="2.0")
        mock_backtest_engine.run.return_value = make_backtest_result(perf)
        opt_result = make_opt_result({"period": 20}, "2.0", perf)
        mock_optimizer.run.return_value = make_opt_report([opt_result])

        report = await engine.analyze(
            strategy_name="test",
            base_params={},
            parameter_spaces=param_spaces,
            config=base_config,
            objective="sharpe",
            train_duration_days=90,
            test_duration_days=30,
            step_days=180,
        )

        wf_result = report.windows[0]
        assert "sharpe_ratio" in wf_result.train_performance
        assert "sharpe_ratio" in wf_result.test_performance
        assert wf_result.train_performance["sharpe_ratio"] == "2.0"


class TestComputeOverfitting:
    def test_empty_results_returns_zero(self, engine: WalkForwardEngine) -> None:
        score, stability = engine.compute_overfitting([])
        assert score == Decimal("0")
        assert stability == {}

    def test_perfect_generalization_zero_score(self, engine: WalkForwardEngine) -> None:
        """Train = test performance → score = 0."""
        w = make_window(0)
        results = [
            WalkForwardResult(
                window=w, train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "1.5"},
                test_performance={"sharpe_ratio": "1.5"},
                optimal_params={"period": 10},
            )
        ]
        score, stability = engine.compute_overfitting(results)
        assert score == Decimal("0")

    def test_extreme_overfitting(self, engine: WalkForwardEngine) -> None:
        """High train, zero test → high score."""
        w = make_window(0)
        results = [
            WalkForwardResult(
                window=w, train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "2.0"},
                test_performance={"sharpe_ratio": "0.0"},
                optimal_params={"period": 10},
            )
        ]
        score, stability = engine.compute_overfitting(results)
        # diff=2.0, denom=2.0, ratio=1.0, score_part=100
        assert score == Decimal("100")

    def test_partial_overfitting(self, engine: WalkForwardEngine) -> None:
        """Moderate gap → moderate score."""
        w = make_window(0)
        results = [
            WalkForwardResult(
                window=w, train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "2.0"},
                test_performance={"sharpe_ratio": "1.6"},
                optimal_params={"period": 10},
            )
        ]
        score, stability = engine.compute_overfitting(results)
        # diff=0.4, denom=2.0, ratio=0.2, score_part=20
        assert score == Decimal("20")

    def test_test_outperforms_train(self, engine: WalkForwardEngine) -> None:
        """Test better than train → clamped to zero."""
        w = make_window(0)
        results = [
            WalkForwardResult(
                window=w, train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "1.0"},
                test_performance={"sharpe_ratio": "2.0"},
                optimal_params={"period": 10},
            )
        ]
        score, stability = engine.compute_overfitting(results)
        assert score == Decimal("0")

    def test_fallback_to_total_return_pct(self, engine: WalkForwardEngine) -> None:
        """When sharpe missing, fallback to total_return_pct."""
        w = make_window(0)
        results = [
            WalkForwardResult(
                window=w, train_result=None, test_result=None,
                train_performance={"total_return_pct": "10.0"},
                test_performance={"total_return_pct": "5.0"},
                optimal_params={"period": 10},
            )
        ]
        score, stability = engine.compute_overfitting(results)
        # diff=5.0, denom=10.0, ratio=0.5, score_part=50
        assert score == Decimal("50")

    def test_no_performance_data(self, engine: WalkForwardEngine) -> None:
        """Empty perf dicts → zero score."""
        w = make_window(0)
        results = [
            WalkForwardResult(
                window=w, train_result=None, test_result=None,
                train_performance={}, test_performance={},
                optimal_params={},
            )
        ]
        score, stability = engine.compute_overfitting(results)
        assert score == Decimal("0")

    def test_parameter_stability_stddev(self, engine: WalkForwardEngine) -> None:
        """Stability measures stddev of numeric params across windows."""
        results = [
            WalkForwardResult(
                window=make_window(0), train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "1.5"},
                test_performance={"sharpe_ratio": "1.4"},
                optimal_params={"period": 10, "mode": "fast"},
            ),
            WalkForwardResult(
                window=make_window(1), train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "1.5"},
                test_performance={"sharpe_ratio": "1.4"},
                optimal_params={"period": 20, "mode": "fast"},
            ),
            WalkForwardResult(
                window=make_window(2), train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "1.5"},
                test_performance={"sharpe_ratio": "1.4"},
                optimal_params={"period": 30, "mode": "fast"},
            ),
        ]
        score, stability = engine.compute_overfitting(results)
        assert "period" in stability
        assert stability["period"] > Decimal("0")  # stddev of [10,20,30] ≈ 8.164966
        # mode is string → not in stability
        assert "mode" not in stability

    def test_single_window_stability_zero(self, engine: WalkForwardEngine) -> None:
        """Only 1 window → stddev = 0."""
        results = [
            WalkForwardResult(
                window=make_window(0), train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "1.5"},
                test_performance={"sharpe_ratio": "1.4"},
                optimal_params={"period": 10},
            ),
        ]
        score, stability = engine.compute_overfitting(results)
        assert stability["period"] == Decimal("0")

    def test_multiple_windows_score_averaged(self, engine: WalkForwardEngine) -> None:
        """Score is average across all windows."""
        results = [
            WalkForwardResult(
                window=make_window(i), train_result=None, test_result=None,
                train_performance={"sharpe_ratio": "2.0"},
                test_performance={"sharpe_ratio": "1.0"},
                optimal_params={"period": 10},
            )
            for i in range(3)
        ]
        score, stability = engine.compute_overfitting(results)
        # Each: diff=1.0, denom=2.0, ratio=0.5, score_part=50
        # Avg = 50
        assert score == Decimal("50")
