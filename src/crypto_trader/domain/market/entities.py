"""Market domain entities and aggregates.

Contains the core market data models that represent
the structure of financial markets.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.common.base import (
    AggregateRoot,
    DomainEntity,
    EntityId,
    ValueObject,
)
from crypto_trader.domain.market.value_objects import (
    CandleInterval,
    ExchangeType,
    Price,
    SymbolCode,
    Volume,
)


class SymbolId(EntityId):
    """Identifier for a trading symbol."""
    pass


class ExchangeId(EntityId):
    """Identifier for an exchange."""
    pass


class Symbol(DomainEntity):
    """A tradeable asset pair on an exchange.

    Attributes:
        id: Unique symbol identifier.
        code: Trading pair code (e.g., BTC/USDT).
        exchange: Exchange this symbol belongs to.
        base_asset: Base currency (e.g., BTC).
        quote_asset: Quote currency (e.g., USDT).
        price_precision: Number of decimal places for price.
        quantity_precision: Number of decimal places for quantity.
        min_quantity: Minimum trade quantity.
        max_quantity: Maximum trade quantity.
        min_notional: Minimum notional value.
        is_active: Whether trading is currently enabled.
        status: Current trading status.
    """

    __slots__ = (
        "_id",
        "_code",
        "_exchange_id",
        "_base_asset",
        "_quote_asset",
        "_price_precision",
        "_quantity_precision",
        "_min_quantity",
        "_max_quantity",
        "_min_notional",
        "_is_active",
        "_status",
        "_created_at",
        "_updated_at",
    )

    def __init__(
        self,
        code: SymbolCode,
        exchange_id: str,
        base_asset: str,
        quote_asset: str,
        price_precision: int = 8,
        quantity_precision: int = 8,
        min_quantity: Decimal | None = None,
        max_quantity: Decimal | None = None,
        min_notional: Decimal | None = None,
        is_active: bool = True,
        status: str = "TRADING",
        symbol_id: str | None = None,
    ) -> None:
        self._id = SymbolId(symbol_id)
        self._code = code
        self._exchange_id = exchange_id
        self._base_asset = base_asset
        self._quote_asset = quote_asset
        self._price_precision = price_precision
        self._quantity_precision = quantity_precision
        self._min_quantity = min_quantity or Decimal("0")
        self._max_quantity = max_quantity or Decimal("0")
        self._min_notional = min_notional or Decimal("0")
        self._is_active = is_active
        self._status = status
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    @property
    def id(self) -> SymbolId:
        return self._id

    @property
    def code(self) -> SymbolCode:
        return self._code

    @property
    def exchange_id(self) -> str:
        return self._exchange_id

    @property
    def base_asset(self) -> str:
        return self._base_asset

    @property
    def quote_asset(self) -> str:
        return self._quote_asset

    @property
    def price_precision(self) -> int:
        return self._price_precision

    @property
    def quantity_precision(self) -> int:
        return self._quantity_precision

    @property
    def min_quantity(self) -> Decimal:
        return self._min_quantity

    @property
    def max_quantity(self) -> Decimal:
        return self._max_quantity

    @property
    def min_notional(self) -> Decimal:
        return self._min_notional

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def status(self) -> str:
        return self._status

    def activate(self) -> None:
        """Enable trading for this symbol."""
        self._is_active = True
        self._status = "TRADING"
        self._updated_at = datetime.now(timezone.utc)

    def deactivate(self, reason: str = "MAINTENANCE") -> None:
        """Disable trading for this symbol."""
        self._is_active = False
        self._status = reason
        self._updated_at = datetime.now(timezone.utc)


class Exchange(DomainEntity):
    """A cryptocurrency exchange connection.

    Represents the exchange as a domain entity, holding
    metadata about the exchange endpoint.
    """

    __slots__ = (
        "_id",
        "_name",
        "_exchange_type",
        "_is_testnet",
        "_is_active",
        "_rate_limit",
        "_created_at",
    )

    def __init__(
        self,
        name: str,
        exchange_type: ExchangeType,
        is_testnet: bool = True,
        is_active: bool = True,
        rate_limit: int = 1200,
        exchange_id: str | None = None,
    ) -> None:
        self._id = ExchangeId(exchange_id)
        self._name = name
        self._exchange_type = exchange_type
        self._is_testnet = is_testnet
        self._is_active = is_active
        self._rate_limit = rate_limit
        self._created_at = datetime.now(timezone.utc)

    @property
    def id(self) -> ExchangeId:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def exchange_type(self) -> ExchangeType:
        return self._exchange_type

    @property
    def is_testnet(self) -> bool:
        return self._is_testnet

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def rate_limit(self) -> int:
        return self._rate_limit


@dataclass(frozen=True)
class OrderBookLevel(ValueObject):
    """A single level in the order book (price + quantity)."""

    price: Decimal = Decimal("0")
    quantity: Decimal = Decimal("0")
    order_count: int = 0


@dataclass
class OrderBook:
    """Aggregate root for the order book state.

    Contains the current bid/ask snapshot for a symbol.
    """

    symbol: str
    exchange: str
    bids: list[OrderBookLevel]
    asks: list[OrderBookLevel]
    timestamp: datetime
    sequence: int = 0

    def spread(self) -> Decimal:
        """Calculate the current bid-ask spread."""
        if not self.bids or not self.asks:
            return Decimal("0")
        return self.asks[0].price - self.bids[0].price

    def mid_price(self) -> Decimal:
        """Calculate the mid price."""
        if not self.bids or not self.asks:
            return Decimal("0")
        return (self.bids[0].price + self.asks[0].price) / Decimal("2")


@dataclass
class Ticker:
    """24-hour ticker statistics for a symbol."""

    symbol: str
    exchange: str
    bid: Decimal
    ask: Decimal
    last: Decimal
    high: Decimal
    low: Decimal
    volume: Decimal
    quote_volume: Decimal
    change_24h: Decimal
    change_percent_24h: Decimal
    timestamp: datetime


@dataclass
class Candlestick:
    """OHLCV candlestick data."""

    symbol: str
    exchange: str
    interval: CandleInterval
    open_time: datetime
    close_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    quote_volume: Decimal = Decimal("0")
    trades: int = 0
    is_closed: bool = False
