"""Trading domain value objects.

Immutable, self-validating types for trading primitives.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto


class OrderSide(Enum):
    """Buy or sell direction."""

    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    """Supported order types."""

    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_LIMIT = "STOP_LOSS_LIMIT"
    TAKE_PROFIT = "TAKE_PROFIT"
    TAKE_PROFIT_LIMIT = "TAKE_PROFIT_LIMIT"


class OrderStatus(Enum):
    """Lifecycle status of an order."""

    PENDING = "PENDING"
    NEW = "NEW"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    PENDING_CANCEL = "PENDING_CANCEL"


class TimeInForce(Enum):
    """Order time-in-force instructions."""

    GTC = "GTC"  # Good 'Till Cancelled
    IOC = "IOC"  # Immediate or Cancel
    FOK = "FOK"  # Fill or Kill
    DAY = "DAY"  # Good for the Day


class PositionSide(Enum):
    """Long or short position."""

    LONG = "LONG"
    SHORT = "SHORT"


class PositionStatus(Enum):
    """Lifecycle status of a position."""

    OPEN = "OPEN"
    CLOSED = "CLOSED"
    LIQUIDATED = "LIQUIDATED"


class StrategyType(Enum):
    """Types of trading strategies."""

    MOMENTUM = "MOMENTUM"
    MEAN_REVERSION = "MEAN_REVERSION"
    ARBITRAGE = "ARBITRAGE"
    GRID = "GRID"
    DCA = "DCA"  # Dollar Cost Average
    CUSTOM = "CUSTOM"


class StrategyStatus(Enum):
    """Lifecycle status of a strategy."""

    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class OrderQuantity:
    """Order quantity with validation."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, "value", Decimal(str(self.value)))
        if self.value <= 0:
            raise ValueError(f"Quantity must be positive: {self.value}")


@dataclass(frozen=True)
class OrderPrice:
    """Order price with validation."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, "value", Decimal(str(self.value)))
        if self.value <= 0:
            raise ValueError(f"Price must be positive: {self.value}")


@dataclass(frozen=True)
class StopPrice:
    """Stop/trigger price for conditional orders."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, "value", Decimal(str(self.value)))
        if self.value <= 0:
            raise ValueError(f"Stop price must be positive: {self.value}")
