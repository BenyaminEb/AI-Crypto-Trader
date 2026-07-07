"""Tests for BacktestRunner.

Sequential and parallel execution modes.
Multiple strategies, error handling.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, PropertyMock

import pytest

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    PerformanceReport,
)
from crypto_trader.application.backtesting.engine import BacktestEngine
from crypto_trader.application.backtesting.runner import BacktestRunner


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def config() -> BacktestConfig:
    return BacktestConfig(
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
        initial_capital=Decimal("100000"),
    )


def make_result(config: BacktestConfig, name: str) -> BacktestResult:
    """Helper to create a fake BacktestResult."""
    return BacktestResult(
        config=config,
        trades=(),
        equity_curve=(Decimal("100000"),),
        equity_timestamps=(config.start_date,),
        performance=PerformanceReport(
            total_return=Decimal("0"),
            total_return_pct=Decimal("0"),
            annualized_return=Decimal("0"),
            max_drawdown=Decimal("0"),
            max_drawdown_pct=Decimal("0"),
            sharpe_ratio=Decimal("0"),
            sortino_ratio=Decimal("0"),
            win_rate=Decimal("0"),
            profit_factor=Decimal("0"),
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            avg_win=Decimal("0"),
            avg_loss=Decimal("0"),
            largest_win=Decimal("0"),
            largest_loss=Decimal("0"),
            avg_holding_bars=Decimal("0"),
            commission_total=Decimal("0"),
            slippage_total=Decimal("0"),
            start_date=config.start_date,
            end_date=config.end_date,
            initial_capital=config.initial_capital,
            final_equity=config.initial_capital,
        ),
        strategy_name=name,
        strategy_params={},
    )


@pytest.fixture
def mock_engine() -> AsyncMock:
    eng = AsyncMock(spec=BacktestEngine)
    return eng


# ── Tests: run() sequential ─────────────────────────────────────────


class TestBacktestRunnerRun:
    async def test_single_strategy(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        mock_engine.run = AsyncMock(return_value=make_result(config, "strat_a"))
        runner = BacktestRunner(mock_engine)
        results = await runner.run(config, [("strat_a", None)])

        assert len(results) == 1
        assert results[0].strategy_name == "strat_a"

    async def test_multiple_strategies_sequential(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        mock_engine.run = AsyncMock()
        mock_engine.run.side_effect = [
            make_result(config, "strat_a"),
            make_result(config, "strat_b"),
            make_result(config, "strat_c"),
        ]
        runner = BacktestRunner(mock_engine)
        results = await runner.run(
            config,
            [("strat_a", None), ("strat_b", {"param": 1}), ("strat_c", None)],
        )

        assert len(results) == 3
        assert [r.strategy_name for r in results] == ["strat_a", "strat_b", "strat_c"]
        assert mock_engine.run.call_count == 3

    async def test_empty_strategies(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        runner = BacktestRunner(mock_engine)
        results = await runner.run(config, [])
        assert results == []

    async def test_with_params(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        mock_engine.run = AsyncMock(return_value=make_result(config, "strat_a"))
        runner = BacktestRunner(mock_engine)
        params = {"fast": 10, "slow": 30}
        await runner.run(config, [("strat_a", params)])

        mock_engine.run.assert_awaited_once_with(config, "strat_a", params)

    async def test_engine_property(self, mock_engine: AsyncMock) -> None:
        runner = BacktestRunner(mock_engine)
        assert runner.engine == mock_engine


# ── Tests: run_parallel() concurrent ────────────────────────────────


class TestBacktestRunnerRunParallel:
    async def test_multiple_strategies_parallel(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        mock_engine.run = AsyncMock()
        mock_engine.run.side_effect = [
            make_result(config, "strat_a"),
            make_result(config, "strat_b"),
        ]
        runner = BacktestRunner(mock_engine)
        results = await runner.run_parallel(
            config,
            [("strat_a", None), ("strat_b", {"x": 1})],
        )

        assert len(results) == 2
        names = {r.strategy_name for r in results}
        assert names == {"strat_a", "strat_b"}

    async def test_parallel_empty(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        runner = BacktestRunner(mock_engine)
        results = await runner.run_parallel(config, [])
        assert results == []

    async def test_parallel_raises_on_error(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        mock_engine.run = AsyncMock(side_effect=ValueError("bad config"))
        runner = BacktestRunner(mock_engine)

        with pytest.raises(RuntimeError, match="Backtest failed for strategy 'bad_strat'"):
            await runner.run_parallel(config, [("bad_strat", None)])

    async def test_parallel_partial_failure(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        """First succeeds, second fails -> RuntimeError raised."""
        mock_engine.run = AsyncMock()
        mock_engine.run.side_effect = [
            make_result(config, "good"),
            ValueError("failure"),
        ]
        runner = BacktestRunner(mock_engine)

        with pytest.raises(RuntimeError, match="Backtest failed for strategy"):
            await runner.run_parallel(config, [("good", None), ("bad", None)])

    async def test_run_and_run_parallel_produce_same_order(
        self, config: BacktestConfig, mock_engine: AsyncMock
    ) -> None:
        """Both methods should preserve strategy order in results."""
        mock_engine.run = AsyncMock()
        mock_engine.run.side_effect = [
            make_result(config, "first"),
            make_result(config, "second"),
            make_result(config, "third"),
        ]
        runner = BacktestRunner(mock_engine)

        seq_results = await runner.run(
            config,
            [("first", None), ("second", None), ("third", None)],
        )
        assert [r.strategy_name for r in seq_results] == ["first", "second", "third"]

        # Reset and test parallel
        mock_engine.run.reset_mock()
        mock_engine.run.side_effect = [
            make_result(config, "first"),
            make_result(config, "second"),
            make_result(config, "third"),
        ]
        par_results = await runner.run_parallel(
            config,
            [("first", None), ("second", None), ("third", None)],
        )
        # gather preserves order
        assert [r.strategy_name for r in par_results] == ["first", "second", "third"]
