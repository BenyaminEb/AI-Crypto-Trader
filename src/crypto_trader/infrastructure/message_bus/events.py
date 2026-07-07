"""Canonical market events for the Event Bus.

Defines the base event model and all supported event types
that flow through the internal event bus.

BROKER-NEUTRAL: Events carry no broker-specific metadata.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from ulid import ULID


@dataclass(frozen=True)
class BusEvent:
    """Base event for all Event Bus messages.

    Every event travelling through the bus carries these fields.
    Subclasses add type-specific payload in the ``payload`` dict.
    """

    event_id: str = field(default_factory=lambda: str(ULID()))
    event_type: str = field(init=False)
    exchange: str = ""
    symbol: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = field(default_factory=dict)
    trace_id: str = field(default_factory=lambda: str(ULID()))

    def __post_init__(self) -> None:
        object.__setattr__(self, "event_type", self.__class__.__name__)

    @property
    def topic(self) -> str:
        """Return the routing topic for subscription matching.

        Format: ``event_type.exchange.symbol`` (parts can be ``*``).
        """
        return f"{self.event_type}.{self.exchange}.{self.symbol}"


@dataclass(frozen=True)
class TickerUpdated(BusEvent):
    """Published when a ticker snapshot arrives."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "bid": None,
        "ask": None,
        "last": None,
        "volume": None,
        "high_24h": None,
        "low_24h": None,
    })


@dataclass(frozen=True)
class OHLCVUpdated(BusEvent):
    """Published when a new candlestick is produced."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "open": None,
        "high": None,
        "low": None,
        "close": None,
        "volume": None,
        "interval": None,
    })


@dataclass(frozen=True)
class OrderBookUpdated(BusEvent):
    """Published when an order book snapshot arrives."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "bids": None,
        "asks": None,
    })


@dataclass(frozen=True)
class TradeReceived(BusEvent):
    """Published when a public trade is received."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "trade_id": None,
        "side": None,
        "price": None,
        "quantity": None,
    })


@dataclass(frozen=True)
class FundingRateUpdated(BusEvent):
    """Published when funding rate data arrives."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "funding_rate": None,
        "funding_time": None,
        "mark_price": None,
    })


@dataclass(frozen=True)
class OpenInterestUpdated(BusEvent):
    """Published when open interest data arrives."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "open_interest": None,
        "value": None,
    })


@dataclass(frozen=True)
class LiquidationReceived(BusEvent):
    """Published when a liquidation event is detected."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "side": None,
        "price": None,
        "quantity": None,
        "position_side": None,
    })


@dataclass(frozen=True)
class Heartbeat(BusEvent):
    """Published periodically to signal the bus is alive."""

    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CollectorStarted(BusEvent):
    """Published when a collector begins polling."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "data_type": None,
        "interval": None,
    })


@dataclass(frozen=True)
class CollectorStopped(BusEvent):
    """Published when a collector stops polling."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "data_type": None,
        "reason": None,
    })


@dataclass(frozen=True)
class CollectorFailed(BusEvent):
    """Published when a collector encounters a fatal error."""

    payload: dict[str, Any] = field(default_factory=lambda: {
        "data_type": None,
        "error": None,
        "consecutive_failures": 0,
    })
