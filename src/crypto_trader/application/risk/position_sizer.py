"""PositionSizer — calculates optimal position sizes."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.risk.calculator import RiskCalculator

DECIMAL_ZERO = Decimal("0")


class PositionSizer:
    """Calculates position sizes using various methods."""

    def __init__(self, calculator: RiskCalculator | None = None) -> None:
        self._calculator = calculator or RiskCalculator()

    def atr_sized(
        self,
        equity: Decimal,
        atr: Decimal,
        risk_percent: Decimal,
        price: Decimal,
    ) -> Decimal:
        return self._calculator.position_size_atr(equity, atr, risk_percent, price)

    def kelly_sized(
        self,
        equity: Decimal,
        win_rate: Decimal,
        avg_win: Decimal,
        avg_loss: Decimal,
        fraction: Decimal = Decimal("0.25"),
    ) -> Decimal:
        return self._calculator.position_size_kelly(
            win_rate, avg_win, avg_loss, equity, fraction
        )

    def fixed_fractional(
        self,
        equity: Decimal,
        risk_percent: Decimal,
        entry: Decimal,
        stop: Decimal,
    ) -> Decimal:
        return self._calculator.position_size_fixed_fractional(
            equity, risk_percent, entry, stop
        )
