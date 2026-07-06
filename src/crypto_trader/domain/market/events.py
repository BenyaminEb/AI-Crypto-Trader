"""Market domain events.

Events emitted by the market bounded context when
market data changes or significant market conditions occur.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.domain.common.base import DomainEvent
from crypto_trader.domain.market.value_objects import CandleInterval


class PriceUpdated(DomainEvent):
    """Emitted when a symbol's last price changes."""

    def __init__(
        self,
        symbol: str,
        exchange: str,
        price: Decimal,
        timestamp: datetime,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.symbol = symbol
        self.exchange = exchange
        self.price = price
        self.timestamp = timestamp


class OrderBookUpdated(DomainEvent):
    """Emitted when the order book is refreshed."""

    def __init__(
        self,
        symbol: str,
        exchange: str,
        bid_price: Decimal,
        ask_price: Decimal,
        spread: Decimal,
        timestamp: datetime,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.symbol = symbol
        self.exchange = exchange
        self.bid_price = bid_price
        self.ask_price = ask_price
        self.spread = spread
        self.timestamp = timestamp


class NewCandlestick(DomainEvent):
    """Emitted when a new candlestick closes."""

    def __init__(
        self,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        open: Decimal,
        high: Decimal,
        low: Decimal,
        close: Decimal,
        volume: Decimal,
        close_time: datetime,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.symbol = symbol
        self.exchange = exchange
        self.interval = interval
        self.open = open
        self.high = high
        self.low = low
        self.close = close
        self.volume = volume
        self.close_time = close_time


class SymbolAdded(DomainEvent):
    """Emitted when a new trading symbol becomes available."""

    def __init__(
        self,
        symbol: str,
        exchange: str,
        base_asset: str,
        quote_asset: str,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.symbol = symbol
        self.exchange = exchange
        self.base_asset = base_asset
        self.quote_asset = quote_asset


class SymbolStatusChanged(DomainEvent):
    """Emitted when a symbol's trading status changes."""

    def __init__(
        self,
        symbol: str,
        exchange: str,
        old_status: str,
        new_status: str,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.symbol = symbol
        self.exchange = exchange
        self.old_status = old_status
        self.new_status = new_status
