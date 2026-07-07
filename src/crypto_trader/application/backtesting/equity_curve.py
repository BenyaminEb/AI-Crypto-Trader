"""EquityCurve — tracks portfolio equity over time during backtest.

Immutable record of equity snapshots. Computes drawdown metrics.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any


class EquityCurve:
    """Records equity values at each timestamp during a backtest.

    Provides max drawdown and max drawdown percentage calculations.
    """

    def __init__(self, initial_capital: Decimal) -> None:
        self._values: list[Decimal] = [initial_capital]
        self._timestamps: list[datetime] = []
        self._peak: Decimal = initial_capital

    def record(self, equity: Decimal, timestamp: datetime) -> None:
        """Record an equity snapshot at *timestamp*."""
        self._values.append(equity)
        self._timestamps.append(timestamp)
        if equity > self._peak:
            self._peak = equity

    def max_drawdown(self) -> Decimal:
        """Return the largest peak-to-trough decline in absolute terms."""
        if len(self._values) < 2:
            return Decimal("0")
        peak = self._values[0]
        max_dd = Decimal("0")
        for v in self._values:
            if v > peak:
                peak = v
            dd = peak - v
            if dd > max_dd:
                max_dd = dd
        return max_dd

    def max_drawdown_pct(self) -> Decimal:
        """Return the largest peak-to-trough decline as a percentage."""
        if len(self._values) < 2:
            return Decimal("0")
        peak = self._values[0]
        max_dd_pct = Decimal("0")
        for v in self._values:
            if v > peak:
                peak = v
            if peak > Decimal("0"):
                dd_pct = (peak - v) / peak * Decimal("100")
                if dd_pct > max_dd_pct:
                    max_dd_pct = dd_pct
        return max_dd_pct

    @property
    def values(self) -> tuple[Decimal, ...]:
        return tuple(self._values)

    @property
    def timestamps(self) -> tuple[datetime, ...]:
        return tuple(self._timestamps)
