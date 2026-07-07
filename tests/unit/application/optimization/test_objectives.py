"""Tests for ObjectiveFunctions.compute() — objective mapping and drawdown negation."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock

import pytest

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    PerformanceReport,
)
from crypto_trader.application.optimization.objectives import ObjectiveFunctions


@pytest.fixture
def mock_result() -> BacktestResult:
    """Build a BacktestResult with controlled performance fields."""
    perf = PerformanceReport(
        total_return=Decimal("5000"),
        total_return_pct=Decimal("5.0"),
        annualized_return=Decimal("0.15"),
        max_drawdown=Decimal("1000"),
        max_drawdown_pct=Decimal("10.0"),
        sharpe_ratio=Decimal("1.5"),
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
    cfg = MagicMock(spec=BacktestConfig)
    return BacktestResult(
        config=cfg,
        trades=(),
        equity_curve=(),
        equity_timestamps=(),
        performance=perf,
        strategy_name="test",
        strategy_params={},
    )


class TestObjectiveFunctions:
    def test_sharpe(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "sharpe") == Decimal("1.5")

    def test_pnl(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "pnl") == Decimal("5000")

    def test_profit_factor(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "profit_factor") == Decimal("2.0")

    def test_sortino(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "sortino") == Decimal("2.0")

    def test_win_rate(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "win_rate") == Decimal("0.6")

    def test_max_drawdown_negated(self, mock_result: BacktestResult) -> None:
        """max_drawdown negated so lower drawdown → higher score."""
        val = ObjectiveFunctions.compute(mock_result, "max_drawdown")
        assert val == Decimal("-10.0")  # 10% becomes -10

    def test_unknown_objective_defaults_zero(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "nonexistent") == Decimal("0")

    def test_empty_string_objective(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "") == Decimal("0")

    def test_garbage_objective_name(self, mock_result: BacktestResult) -> None:
        assert ObjectiveFunctions.compute(mock_result, "foobar") == Decimal("0")

    def test_all_objectives_map(self, mock_result: BacktestResult) -> None:
        """Verify every valid objective key produces a non-zero result (except drawdown which is -10)."""
        for obj in ("sharpe", "pnl", "profit_factor", "max_drawdown", "sortino", "win_rate"):
            val = ObjectiveFunctions.compute(mock_result, obj)
            assert val != Decimal("0") or obj == "max_drawdown"
