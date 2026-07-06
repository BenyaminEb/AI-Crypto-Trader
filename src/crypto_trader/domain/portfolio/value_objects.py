"""Portfolio domain value objects.

Immutable financial primitives for portfolio management.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto


class Currency(Enum):
    """Supported fiat and crypto currencies."""

    USD = "USD"
    USDT = "USDT"
    USDC = "USDC"
    BTC = "BTC"
    ETH = "ETH"
    EUR = "EUR"
    BNB = "BNB"
    SOL = "SOL"


class RiskTier(Enum):
    """Risk tolerance tiers."""

    CONSERVATIVE = "CONSERVATIVE"
    MODERATE = "MODERATE"
    AGGRESSIVE = "AGGRESSIVE"
    CUSTOM = "CUSTOM"


class AllocationType(Enum):
    """Portfolio allocation strategies."""

    EQUAL_WEIGHT = "EQUAL_WEIGHT"
    MARKET_CAP = "MARKET_CAP"
    RISK_PARITY = "RISK_PARITY"
    VOLATILITY_TARGET = "VOLATILITY_TARGET"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True)
class Money:
    """Monetary value with currency."""

    amount: Decimal
    currency: Currency = Currency.USDT

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            object.__setattr__(self, "amount", Decimal(str(self.amount)))
        if self.amount < 0:
            raise ValueError(f"Money amount cannot be negative: {self.amount}")

    def __add__(self, other: Money) -> Money:
        if self.currency != other.currency:
            raise ValueError(f"Cannot add {self.currency} and {other.currency}")
        return Money(amount=self.amount + other.amount, currency=self.currency)

    def __sub__(self, other: Money) -> Money:
        if self.currency != other.currency:
            raise ValueError(f"Cannot subtract {self.currency} and {other.currency}")
        return Money(amount=self.amount - other.amount, currency=self.currency)

    def __mul__(self, factor: Decimal | int | float) -> Money:
        return Money(amount=self.amount * Decimal(str(factor)), currency=self.currency)

    def __str__(self) -> str:
        return f"{self.amount:.2f} {self.currency.value}"


@dataclass(frozen=True)
class Allocation:
    """Asset allocation with target percentage."""

    symbol: str
    target_percent: Decimal  # 0.0 to 100.0
    current_percent: Decimal = Decimal("0")
    rebalance_threshold: Decimal = Decimal("5.0")  # % deviation trigger

    def needs_rebalance(self) -> bool:
        """Check if this allocation needs rebalancing."""
        deviation = abs(self.current_percent - self.target_percent)
        return deviation >= self.rebalance_threshold
