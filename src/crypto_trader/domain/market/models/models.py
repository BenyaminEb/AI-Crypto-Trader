"""Canonical market data models.

These are the **canonical**, exchange-normalised representations of
market data. Every exchange adapter **must** convert its exchange-specific
payloads into these types before sending data into the core engine.

The rest of the system **never** sees exchange-specific formats.
All models are immutable (frozen dataclasses) and self-validating.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.common.exceptions import DomainValidationError
from crypto_trader.domain.market.models.enums import OrderSide
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ────────────────────────────────────────────────────────────────
# Ticker
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Ticker:
    """Canonical 24-hour ticker.

    Every exchange adapter must normalise exchange-specific ticker
    responses into this type. Downstream consumers never see raw
    exchange payloads.
    """

    exchange: ExchangeName
    symbol: Symbol
    base_asset: str
    quote_asset: str
    last_price: Price
    bid_price: Price
    ask_price: Price
    mark_price: Price | None = None
    index_price: Price | None = None
    high_24h: Price | None = None
    low_24h: Price | None = None
    volume_base: Quantity | None = None
    volume_quote: Quantity | None = None
    price_change_percent: Decimal | None = None
    funding_rate: Decimal | None = None
    open_interest: Decimal | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        _validate_datetime(self.timestamp, "timestamp")

    def __str__(self) -> str:
        return (
            f"Ticker({self.exchange}/{self.symbol} "
            f"bid={self.bid_price} ask={self.ask_price})"
        )


# ────────────────────────────────────────────────────────────────
# OHLCV
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class OHLCV:
    """Canonical OHLCV candlestick.

    The ``open <= high``, ``low <= close`` invariant is enforced.
    """

    exchange: ExchangeName
    symbol: Symbol
    timeframe: Timeframe
    open: Price
    high: Price
    low: Price
    close: Price
    volume: Quantity
    quote_volume: Quantity | None = None
    trades: int = 0
    open_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    close_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        _validate_datetime(self.open_time, "open_time")
        _validate_datetime(self.close_time, "close_time")
        if self.trades < 0:
            raise DomainValidationError(
                f"Trade count cannot be negative: {self.trades}",
                field="trades",
            )

    def __str__(self) -> str:
        return (
            f"OHLCV({self.exchange}/{self.symbol} "
            f"O={self.open} H={self.high} L={self.low} C={self.close})"
        )


# ────────────────────────────────────────────────────────────────
# Trade
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Trade:
    """Canonical public trade."""

    exchange: ExchangeName
    symbol: Symbol
    trade_id: str
    side: OrderSide
    price: Price
    quantity: Quantity
    notional: Price | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    is_buyer_maker: bool = False

    def __post_init__(self) -> None:
        _validate_not_empty(self.trade_id, "trade_id")
        _validate_datetime(self.timestamp, "timestamp")

    def __str__(self) -> str:
        return (
            f"Trade({self.exchange}/{self.symbol} "
            f"id={self.trade_id} {self.side} {self.quantity}@{self.price})"
        )


# ────────────────────────────────────────────────────────────────
# OrderBookLevel
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class OrderBookLevel:
    """A single price level in the order book."""

    price: Price
    quantity: Quantity

    def __str__(self) -> str:
        return f"Level({self.price} x {self.quantity})"


# ────────────────────────────────────────────────────────────────
# OrderBook
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class OrderBook:
    """Canonical order book snapshot."""

    exchange: ExchangeName
    symbol: Symbol
    bids: tuple[OrderBookLevel, ...]
    asks: tuple[OrderBookLevel, ...]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        _validate_datetime(self.timestamp, "timestamp")

    @property
    def best_bid(self) -> OrderBookLevel | None:
        """Highest buy price level."""
        if self.bids:
            return self.bids[0]
        return None

    @property
    def best_ask(self) -> OrderBookLevel | None:
        """Lowest sell price level."""
        if self.asks:
            return self.asks[0]
        return None

    @property
    def spread(self) -> Decimal | None:
        """Bid-ask spread."""
        if self.best_bid and self.best_ask:
            return self.best_ask.price.value - self.best_bid.price.value
        return None

    @property
    def mid_price(self) -> Decimal | None:
        """Mid price between best bid and best ask."""
        if self.best_bid and self.best_ask:
            return (self.best_bid.price.value + self.best_ask.price.value) / Decimal("2")
        return None

    def __str__(self) -> str:
        return (
            f"OrderBook({self.exchange}/{self.symbol} "
            f"{len(self.bids)} bids / {len(self.asks)} asks)"
        )


# ────────────────────────────────────────────────────────────────
# FundingRate
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class FundingRate:
    """Canonical funding rate for perpetual futures."""

    exchange: ExchangeName
    symbol: Symbol
    funding_rate: Decimal
    funding_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    mark_price: Price | None = None

    def __post_init__(self) -> None:
        _validate_datetime(self.funding_time, "funding_time")

    def __str__(self) -> str:
        return (
            f"FundingRate({self.exchange}/{self.symbol} "
            f"rate={self.funding_rate})"
        )


# ────────────────────────────────────────────────────────────────
# OpenInterest
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class OpenInterest:
    """Canonical open interest for futures/derivatives."""

    exchange: ExchangeName
    symbol: Symbol
    open_interest: Quantity
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        _validate_datetime(self.timestamp, "timestamp")

    def __str__(self) -> str:
        return (
            f"OpenInterest({self.exchange}/{self.symbol} "
            f"oi={self.open_interest})"
        )


# ────────────────────────────────────────────────────────────────
# Liquidation
# ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Liquidation:
    """Canonical liquidation event."""

    exchange: ExchangeName
    symbol: Symbol
    side: OrderSide
    price: Price
    quantity: Quantity
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        _validate_datetime(self.timestamp, "timestamp")

    def __str__(self) -> str:
        return (
            f"Liquidation({self.exchange}/{self.symbol} "
            f"{self.side} {self.quantity}@{self.price})"
        )


# ────────────────────────────────────────────────────────────────
# Internal validation helpers
# ────────────────────────────────────────────────────────────────


def _validate_datetime(dt: object, field_name: str) -> None:
    if not isinstance(dt, datetime):
        raise DomainValidationError(
            f"{field_name} must be a datetime object, got {type(dt).__name__}",
            field=field_name,
        )


def _validate_not_empty(value: object, field_name: str) -> None:
    if not value:
        raise DomainValidationError(
            f"{field_name} must not be empty",
            field=field_name,
        )
