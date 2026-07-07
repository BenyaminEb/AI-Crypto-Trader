"""ExposureManager — tracks and manages exposure limits."""
from __future__ import annotations

from decimal import Decimal

DECIMAL_ZERO = Decimal("0")


class ExposureManager:
    """Tracks current exposure across symbols and exchanges.

    Updated by RiskEngine when signals are approved.
    """

    def __init__(self) -> None:
        self._symbol_exposure: dict[str, Decimal] = {}
        self._exchange_exposure: dict[str, Decimal] = {}
        self._total_exposure: Decimal = DECIMAL_ZERO
        self._daily_loss: Decimal = DECIMAL_ZERO

    @property
    def symbol_exposure(self) -> dict[str, Decimal]:
        return dict(self._symbol_exposure)

    @property
    def exchange_exposure(self) -> dict[str, Decimal]:
        return dict(self._exchange_exposure)

    @property
    def total_exposure(self) -> Decimal:
        return self._total_exposure

    @property
    def daily_loss(self) -> Decimal:
        return self._daily_loss

    def add_exposure(self, symbol: str, exchange: str, amount: Decimal) -> None:
        self._symbol_exposure[symbol] = self._symbol_exposure.get(symbol, DECIMAL_ZERO) + amount
        self._exchange_exposure[exchange] = self._exchange_exposure.get(exchange, DECIMAL_ZERO) + amount
        self._total_exposure += amount

    def remove_exposure(self, symbol: str, exchange: str, amount: Decimal) -> None:
        self._symbol_exposure[symbol] = max(DECIMAL_ZERO, self._symbol_exposure.get(symbol, DECIMAL_ZERO) - amount)
        self._exchange_exposure[exchange] = max(DECIMAL_ZERO, self._exchange_exposure.get(exchange, DECIMAL_ZERO) - amount)
        self._total_exposure = max(DECIMAL_ZERO, self._total_exposure - amount)

    def record_loss(self, amount: Decimal) -> None:
        self._daily_loss += amount

    def reset_daily(self) -> None:
        self._daily_loss = DECIMAL_ZERO

    def reset(self) -> None:
        self._symbol_exposure.clear()
        self._exchange_exposure.clear()
        self._total_exposure = DECIMAL_ZERO
        self._daily_loss = DECIMAL_ZERO

    def to_profile(self) -> dict[str, Decimal]:
        return {
            "total_exposure": self._total_exposure,
            "daily_loss": self._daily_loss,
        }
