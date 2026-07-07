"""DrawdownMonitor — tracks peak equity and drawdown."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.risk.calculator import RiskCalculator

DECIMAL_ZERO = Decimal("0")


class DrawdownMonitor:
    """Tracks equity peak and current drawdown."""

    def __init__(self) -> None:
        self._peak_equity: Decimal = DECIMAL_ZERO
        self._current_drawdown: Decimal = DECIMAL_ZERO
        self._max_drawdown: Decimal = DECIMAL_ZERO

    @property
    def peak_equity(self) -> Decimal:
        return self._peak_equity

    @property
    def current_drawdown_percent(self) -> Decimal:
        return self._current_drawdown

    @property
    def max_drawdown_percent(self) -> Decimal:
        return self._max_drawdown

    def update_equity(self, equity: Decimal) -> None:
        """Update equity reading and recalculate drawdown."""
        if equity > self._peak_equity:
            self._peak_equity = equity
            self._current_drawdown = DECIMAL_ZERO
        else:
            dd = RiskCalculator.drawdown_percent(equity, self._peak_equity)
            self._current_drawdown = dd
            if dd > self._max_drawdown:
                self._max_drawdown = dd

    def reset(self) -> None:
        self._peak_equity = DECIMAL_ZERO
        self._current_drawdown = DECIMAL_ZERO
        self._max_drawdown = DECIMAL_ZERO
