"""Objective function calculators for optimization.

Computes scalar objective value from BacktestResult for a given metric.
"""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.backtesting.base import BacktestResult


class ObjectiveFunctions:
    """Compute objective values from backtest results."""

    @staticmethod
    def compute(result: BacktestResult, objective: str) -> Decimal:
        """Compute objective value from backtest result.

        For drawdown metrics, negate so lower drawdown = higher score
        (optimizer maximizes by default).
        """
        mapping = {
            "sharpe": result.performance.sharpe_ratio,
            "pnl": result.performance.total_return,
            "profit_factor": result.performance.profit_factor,
            "max_drawdown": result.performance.max_drawdown_pct,
            "sortino": result.performance.sortino_ratio,
            "win_rate": result.performance.win_rate,
        }

        val = mapping.get(objective, Decimal("0"))
        # For drawdown, lower is better — negate for maximization
        if objective == "max_drawdown":
            return -val
        return val
