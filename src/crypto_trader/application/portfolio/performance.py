"""Performance tracking and P&L calculations."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

DECIMAL_ZERO = Decimal("0")
DECIMAL_100 = Decimal("100")


class PnLCalculator:
    """Pure P&L calculations."""

    @staticmethod
    def total_pnl(realized: Decimal, unrealized: Decimal) -> Decimal:
        return realized + unrealized

    @staticmethod
    def return_percent(pnl: Decimal, initial_capital: Decimal) -> Decimal:
        if initial_capital <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        return (pnl / initial_capital * DECIMAL_100).quantize(Decimal("0.01"))

    @staticmethod
    def daily_return(
        today_equity: Decimal,
        yesterday_equity: Decimal,
    ) -> Decimal:
        if yesterday_equity <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        return ((today_equity - yesterday_equity) / yesterday_equity).quantize(Decimal("0.0001"))


class PerformanceTracker:
    """Tracks performance history and computes aggregate metrics."""

    def __init__(self) -> None:
        self._equity_curve: list[Decimal] = []
        self._daily_returns: list[Decimal] = []

    @property
    def equity_curve(self) -> list[Decimal]:
        return list(self._equity_curve)

    @property
    def daily_returns(self) -> list[Decimal]:
        return list(self._daily_returns)

    def record_equity(self, equity: Decimal) -> None:
        if self._equity_curve:
            prev = self._equity_curve[-1]
            daily_ret = PnLCalculator.daily_return(equity, prev)
            self._daily_returns.append(daily_ret)
        self._equity_curve.append(equity)

    def sharpe_ratio(
        self,
        risk_free_rate: Decimal = Decimal("0.02"),
    ) -> Decimal:
        """Annualized Sharpe ratio from daily returns."""
        n = len(self._daily_returns)
        if n < 2:
            return DECIMAL_ZERO
        avg_return = sum(self._daily_returns) / Decimal(str(n))
        variance = sum(
            (r - avg_return) ** 2 for r in self._daily_returns
        ) / Decimal(str(n - 1))
        if variance <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        daily_rfr = risk_free_rate / Decimal("365")
        excess = avg_return - daily_rfr
        return (excess / variance.sqrt() * Decimal(str(n ** 0.5))).quantize(Decimal("0.01"))

    def sortino_ratio(
        self,
        risk_free_rate: Decimal = Decimal("0.02"),
    ) -> Decimal:
        """Sortino ratio — uses downside deviation only."""
        n = len(self._daily_returns)
        if n < 2:
            return DECIMAL_ZERO
        avg_return = sum(self._daily_returns) / Decimal(str(n))
        neg_returns = [r for r in self._daily_returns if r < DECIMAL_ZERO]
        if not neg_returns:
            return Decimal("999")  # No downside = perfect
        downside_var = sum(r ** 2 for r in neg_returns) / Decimal(str(n))
        if downside_var <= DECIMAL_ZERO:
            return Decimal("999")
        daily_rfr = risk_free_rate / Decimal("365")
        excess = avg_return - daily_rfr
        return (excess / downside_var.sqrt()).quantize(Decimal("0.01"))

    def max_drawdown(self) -> Decimal:
        """Maximum drawdown percentage from equity curve."""
        if not self._equity_curve:
            return DECIMAL_ZERO
        peak = self._equity_curve[0]
        max_dd = DECIMAL_ZERO
        for equity in self._equity_curve:
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak * DECIMAL_100 if peak > DECIMAL_ZERO else DECIMAL_ZERO
            if dd > max_dd:
                max_dd = dd
        return max_dd.quantize(Decimal("0.01"))

    def reset(self) -> None:
        self._equity_curve.clear()
        self._daily_returns.clear()
