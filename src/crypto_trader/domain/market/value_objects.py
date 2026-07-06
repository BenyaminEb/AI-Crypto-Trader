"""Market domain value objects.

Immutable, self-validating types for market data primitives.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto
from typing import Final


class ExchangeType(Enum):
    """Supported cryptocurrency exchanges."""

    BINANCE = auto()
    COINBASE = auto()
    KRAKEN = auto()
    BYBIT = auto()
    OKX = auto()


class CandleInterval(Enum):
    """Candlestick time intervals."""

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"


@dataclass(frozen=True)
class SymbolCode:
    """Trading pair symbol code (e.g., BTC/USDT).

    Always stored and compared in normalized form.
    """

    base: str
    quote: str
    separator: str = "/"

    def __post_init__(self) -> None:
        # Normalize to uppercase
        if self.base != self.base.upper() or self.quote != self.quote.upper():
            object.__setattr__(self, "base", self.base.upper())
            object.__setattr__(self, "quote", self.quote.upper())

    @property
    def code(self) -> str:
        return f"{self.base}{self.separator}{self.quote}"

    @property
    def flat(self) -> str:
        """Flat representation for exchange APIs."""
        return f"{self.base}{self.quote}"

    @classmethod
    def from_string(cls, value: str, separator: str = "/") -> SymbolCode:
        """Parse a symbol string like 'BTC/USDT' or 'BTCUSDT'."""
        if separator in value:
            parts = value.split(separator, 1)
        elif value.endswith("USDT"):
            parts = [value[: -len("USDT")], "USDT"]
        elif value.endswith("USD"):
            parts = [value[: -len("USD")], "USD"]
        elif value.endswith("BTC"):
            parts = [value[: -len("BTC")], "BTC"]
        else:
            # Split roughly in half (common pattern like ETHBTC)
            mid = len(value) // 2
            parts = [value[:mid], value[mid:]]

        return cls(base=parts[0].upper(), quote=parts[1].upper(), separator=separator)

    def __str__(self) -> str:
        return self.code

    def __repr__(self) -> str:
        return f"SymbolCode({self.code})"


@dataclass(frozen=True)
class Price:
    """Monetary price with validation."""

    value: Decimal
    precision: int = 8
    currency: str = "USDT"

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, "value", Decimal(str(self.value)))
        if self.value < 0:
            raise ValueError(f"Price cannot be negative: {self.value}")

    def __str__(self) -> str:
        return f"{self.value:.{self.precision}f} {self.currency}"


@dataclass(frozen=True)
class Volume:
    """Trading volume with validation."""

    value: Decimal
    precision: int = 8

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, "value", Decimal(str(self.value)))
        if self.value < 0:
            raise ValueError(f"Volume cannot be negative: {self.value}")

    def __str__(self) -> str:
        return f"{self.value:.{self.precision}f}"
