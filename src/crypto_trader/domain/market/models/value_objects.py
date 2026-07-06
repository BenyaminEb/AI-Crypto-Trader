"""Canonical market data value objects.

Immutable, self-validating types used by every canonical market data model.
These ensure that data entering the core engine is always well-formed.

Every value object is a frozen dataclass to guarantee immutability.
Validation happens at construction time via ``__post_init__``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, ClassVar

from crypto_trader.domain.common.exceptions import DomainValidationError


# ────────────────────────────────────────────────────────────────
# Compiled validation patterns
# ────────────────────────────────────────────────────────────────

_SYMBOL_PATTERN: re.Pattern[str] = re.compile(
    r"^[A-Z0-9]{2,10}/[A-Z0-9]{2,10}$"
)

_EXCHANGE_NAME_PATTERN: re.Pattern[str] = re.compile(
    r"^[a-z][a-z0-9_]{0,31}$"
)

_TIMEFRAME_PATTERN: re.Pattern[str] = re.compile(
    r"^[1-9]\d*[mhdwM]$"
)


# ────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────


def _to_decimal(value: Any, field: str) -> Decimal:
    """Convert *value* to Decimal, raising on invalid input."""
    try:
        return Decimal(str(value))
    except Exception as exc:
        raise DomainValidationError(
            f"Invalid decimal value for {field}: {value!r}",
            field=field,
        ) from exc


def _validate_not_none(value: Any, field: str) -> None:
    if value is None:
        raise DomainValidationError(
            f"{field} must not be None",
            field=field,
        )


# ────────────────────────────────────────────────────────────────
# Symbol
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Symbol:
    """A normalised trading pair symbol.

    Always stored as ``BASE/QUOTE`` (e.g. ``BTC/USDT``).
    Exchanges that use different formats (``BTCUSDT``, ``BTC-USDT``)
    must be converted before constructing this object.

    Raises ``DomainValidationError`` on invalid format.
    """

    value: str

    def __post_init__(self) -> None:
        _validate_not_none(self.value, "Symbol.value")
        if not _SYMBOL_PATTERN.match(self.value):
            raise DomainValidationError(
                f"Invalid symbol format: {self.value!r}. "
                f"Expected format: BASE/QUOTE (e.g. BTC/USDT)",
                field="value",
            )

    @property
    def base(self) -> str:
        """Base asset, e.g. ``BTC``."""
        return self.value.split("/")[0]

    @property
    def quote(self) -> str:
        """Quote asset, e.g. ``USDT``."""
        return self.value.split("/")[1]

    @property
    def flat(self) -> str:
        """Flat representation without separator, e.g. ``BTCUSDT``."""
        return self.value.replace("/", "")

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"Symbol({self.value})"


# ────────────────────────────────────────────────────────────────
# ExchangeName
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ExchangeName:
    """A validated exchange name.

    Must be a lowercase alphanumeric string (underscores allowed),
    between 1 and 32 characters.
    """

    value: str

    def __post_init__(self) -> None:
        _validate_not_none(self.value, "ExchangeName.value")
        if not _EXCHANGE_NAME_PATTERN.match(self.value):
            raise DomainValidationError(
                f"Invalid exchange name: {self.value!r}. "
                f"Expected lowercase alphanumeric (1-32 chars).",
                field="value",
            )

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"ExchangeName({self.value})"


# ────────────────────────────────────────────────────────────────
# Timeframe
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Timeframe:
    """A candlestick timeframe interval.

    Valid patterns: ``1m``, ``5m``, ``15m``, ``30m``, ``1h``, ``4h``,
    ``1d``, ``1w``, ``1M`` (monthly).
    Uses the same notation as the exchange standard.
    """

    value: str

    #: Well-known timeframes for easy reference.
    M1: ClassVar[str] = "1m"
    M5: ClassVar[str] = "5m"
    M15: ClassVar[str] = "15m"
    M30: ClassVar[str] = "30m"
    H1: ClassVar[str] = "1h"
    H4: ClassVar[str] = "4h"
    D1: ClassVar[str] = "1d"
    W1: ClassVar[str] = "1w"

    def __post_init__(self) -> None:
        _validate_not_none(self.value, "Timeframe.value")
        if not _TIMEFRAME_PATTERN.match(self.value):
            raise DomainValidationError(
                f"Invalid timeframe: {self.value!r}. "
                f"Expected pattern like 1m, 5m, 1h, 1d, 1w.",
                field="value",
            )

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"Timeframe({self.value})"


# ────────────────────────────────────────────────────────────────
# Price
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Price:
    """A validated non-negative price value."""

    value: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _to_decimal(self.value, "Price.value"))
        if self.value < 0:
            raise DomainValidationError(
                f"Price cannot be negative: {self.value}",
                field="value",
            )

    def __str__(self) -> str:
        return f"{self.value:f}"

    def __repr__(self) -> str:
        return f"Price({self.value})"


# ────────────────────────────────────────────────────────────────
# Quantity
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Quantity:
    """A validated non-negative quantity."""

    value: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _to_decimal(self.value, "Quantity.value"))
        if self.value < 0:
            raise DomainValidationError(
                f"Quantity cannot be negative: {self.value}",
                field="value",
            )

    def __str__(self) -> str:
        return f"{self.value:f}"

    def __repr__(self) -> str:
        return f"Quantity({self.value})"


# ────────────────────────────────────────────────────────────────
# Percentage
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Percentage:
    """A validated percentage value.

    Stored as a decimal fraction (e.g. ``0.05`` = 5%).
    Valid range: ``[-100.0, 100.0]``.
    """

    value: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _to_decimal(self.value, "Percentage.value"))
        if self.value < -100 or self.value > 100:
            raise DomainValidationError(
                f"Percentage must be between -100 and 100: {self.value}",
                field="value",
            )

    def as_percent(self) -> Decimal:
        """Return the value as a human-readable percentage."""
        return self.value * 100

    def __str__(self) -> str:
        return f"{self.value:f}"

    def __repr__(self) -> str:
        return f"Percentage({self.value})"


# ────────────────────────────────────────────────────────────────
# Money
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Money:
    """A monetary amount with currency and validation.

    The amount must be non-negative.
    """

    value: Decimal
    currency: str = "USDT"

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _to_decimal(self.value, "Money.value"))
        _validate_not_none(self.currency, "Money.currency")
        if not self.currency:
            raise DomainValidationError(
                "Currency must not be empty",
                field="currency",
            )
        if self.value < 0:
            raise DomainValidationError(
                f"Money value cannot be negative: {self.value}",
                field="value",
            )

    def __str__(self) -> str:
        return f"{self.value:f} {self.currency}"

    def __repr__(self) -> str:
        return f"Money({self.value} {self.currency})"
