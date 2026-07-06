"""Base exchange adapter interface.

Defines the contract that ALL exchange adapters must satisfy.
Every exchange — whether real, mock, or future — implements this ABC.

Following the port/adapter pattern for clean domain isolation.
The domain layer depends on this abstraction; concrete adapters
live in plugins/exchanges/<name>/adapter.py and are loaded dynamically.
"""

from __future__ import annotations

import abc
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


# ────────────────────────────────────────────────────────────────
# Standardised data transfer objects (DTOs) for exchange data
# Every adapter MUST normalise exchange-specific responses into
# these types before returning them to the application layer.
# ────────────────────────────────────────────────────────────────


@dataclass
class ExchangeMarket:
    """Standardised trading market/symbol definition."""

    symbol: str
    base: str
    quote: str
    active: bool = True
    price_precision: int = 8
    quantity_precision: int = 8
    min_quantity: Decimal = Decimal("0")
    max_quantity: Decimal = Decimal("0")
    min_notional: Decimal = Decimal("0")
    step_size: Decimal = Decimal("0")
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeTicker:
    """Standardised 24-hour ticker."""

    symbol: str
    bid: Decimal
    ask: Decimal
    last: Decimal
    high: Decimal
    low: Decimal
    volume: Decimal
    quote_volume: Decimal | None = None
    change_24h: Decimal | None = None
    change_percent_24h: Decimal | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeOrderBook:
    """Standardised order book snapshot."""

    symbol: str
    bids: list[list[Decimal]] = field(default_factory=list)  # [[price, qty], ...]
    asks: list[list[Decimal]] = field(default_factory=list)  # [[price, qty], ...]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeCandle:
    """Standardised OHLCV candlestick."""

    symbol: str
    interval: str
    open_time: datetime
    close_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    quote_volume: Decimal = Decimal("0")
    trades: int = 0
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeTrade:
    """Standardised public trade."""

    symbol: str
    id: str
    price: Decimal
    quantity: Decimal
    side: str  # "BUY" or "SELL"
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeBalance:
    """Standardised asset balance."""

    asset: str
    free: Decimal
    locked: Decimal
    total: Decimal
    usd_value: Decimal | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangePosition:
    """Standardised position."""

    symbol: str
    side: str  # "LONG" or "SHORT"
    quantity: Decimal
    entry_price: Decimal
    current_price: Decimal
    liquidation_price: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")
    leverage: int = 1
    margin: Decimal = Decimal("0")
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeOpenOrder:
    """Standardised open order."""

    id: str
    symbol: str
    side: str  # "BUY" or "SELL"
    order_type: str  # "LIMIT", "MARKET", etc.
    quantity: Decimal
    filled_quantity: Decimal
    remaining_quantity: Decimal
    status: str
    price: Decimal | None = None
    stop_price: Decimal | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeOrderRequest:
    """Standardised order request sent TO an exchange."""

    symbol: str
    side: str  # "BUY" or "SELL"
    order_type: str  # "LIMIT", "MARKET", "STOP_LOSS", etc.
    quantity: Decimal
    price: Decimal | None = None
    stop_price: Decimal | None = None
    time_in_force: str = "GTC"
    client_order_id: str | None = None


@dataclass
class ExchangeOrderResponse:
    """Standardised order response FROM an exchange."""

    exchange_order_id: str
    symbol: str
    side: str
    order_type: str
    status: str
    filled_quantity: Decimal
    remaining_quantity: Decimal
    price: Decimal | None = None
    stop_price: Decimal | None = None
    fills: list[dict[str, Any]] = field(default_factory=list)
    commission: Decimal = Decimal("0")
    commission_asset: str = ""
    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_response: dict[str, Any] = field(default_factory=dict)


# ────────────────────────────────────────────────────────────────
# Base adapter — every exchange plugin MUST implement this ABC.
# ────────────────────────────────────────────────────────────────


class BaseExchangeAdapter(abc.ABC):
    """Abstract base for all exchange adapters.

    Every exchange — Toobit, MEXC, Bitunix, LBank, KCEX, Ourbit,
    or any future plugin — must implement every abstract method.

    Adapters are loaded dynamically via PluginLoader and registered
    in the ExchangeRegistry. No adapter is ever imported directly
    by application code.
    """

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        testnet: bool = True,
        **kwargs: Any,
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._testnet = testnet
        self._is_connected: bool = False

    # ── Lifecycle ───────────────────────────────────────────────

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Human-readable exchange name, e.g. 'toobit', 'mexc'."""
        ...

    @property
    @abc.abstractmethod
    def display_name(self) -> str:
        """Capitalised display name, e.g. 'Toobit', 'MEXC'."""
        ...

    @property
    def is_connected(self) -> bool:
        """Whether the adapter currently holds a live connection."""
        return self._is_connected

    @abc.abstractmethod
    async def connect(self) -> None:
        """Open connections to the exchange (REST + WebSocket).

        Must be called before any data or trading methods.
        Should be idempotent.
        """
        ...

    @abc.abstractmethod
    async def disconnect(self) -> None:
        """Close all connections gracefully.

        Must be safe to call multiple times.
        """
        ...

    @abc.abstractmethod
    async def ping(self) -> bool:
        """Check whether the exchange API is reachable.

        Returns True if the exchange responds within timeout.
        """
        ...

    # ── Market data ─────────────────────────────────────────────

    @abc.abstractmethod
    async def load_markets(self) -> list[ExchangeMarket]:
        """Fetch all available trading pairs/markets.

        Returns a list of ExchangeMarket with full metadata.
        The result should be cached by the caller.
        """
        ...

    @abc.abstractmethod
    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        """Latest 24-hour ticker for a single symbol."""
        ...

    @abc.abstractmethod
    async def fetch_order_book(
        self, symbol: str, limit: int = 100
    ) -> ExchangeOrderBook:
        """Order book depth snapshot."""
        ...

    @abc.abstractmethod
    async def fetch_ohlcv(
        self,
        symbol: str,
        interval: str = "1m",
        limit: int = 100,
        since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        """OHLCV candlestick data.

        Standard intervals: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w.
        """
        ...

    @abc.abstractmethod
    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None
    ) -> list[ExchangeTrade]:
        """Recent public trades."""
        ...

    # ── Account / portfolio ─────────────────────────────────────

    @abc.abstractmethod
    async def fetch_balance(self) -> list[ExchangeBalance]:
        """All asset balances on the exchange account."""
        ...

    @abc.abstractmethod
    async def fetch_positions(self) -> list[ExchangePosition]:
        """All open positions (futures / margin)."""
        ...

    @abc.abstractmethod
    async def fetch_open_orders(
        self, symbol: str | None = None
    ) -> list[ExchangeOpenOrder]:
        """All currently open orders."""
        ...

    # ── Trading ─────────────────────────────────────────────────

    @abc.abstractmethod
    async def place_order(
        self, request: ExchangeOrderRequest
    ) -> ExchangeOrderResponse:
        """Place a new order on the exchange."""
        ...

    @abc.abstractmethod
    async def cancel_order(
        self, symbol: str, exchange_order_id: str
    ) -> dict[str, Any]:
        """Cancel an open order by exchange-assigned ID."""
        ...

    @abc.abstractmethod
    async def get_order_status(
        self, symbol: str, exchange_order_id: str
    ) -> ExchangeOrderResponse:
        """Query the current state of an order."""
        ...

    # ── Rate limiting ───────────────────────────────────────────

    @abc.abstractmethod
    async def check_rate_limit(self) -> tuple[int, int]:
        """(remaining_calls, reset_time_seconds)."""
        ...

    # ── WebSocket streams (future) ──────────────────────────────

    async def subscribe_ticker(
        self, symbols: list[str]
    ) -> AsyncIterator[ExchangeTicker]:
        """Real-time ticker stream (optional)."""
        yield  # pragma: no cover
        return  # pragma: no cover

    async def subscribe_order_book(
        self, symbols: list[str]
    ) -> AsyncIterator[ExchangeOrderBook]:
        """Real-time order book stream (optional)."""
        yield  # pragma: no cover
        return  # pragma: no cover

    # ── Helpers ─────────────────────────────────────────────────

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name}, connected={self._is_connected})"

    def __str__(self) -> str:
        return f"{self.display_name} [{self.name}] {'●' if self._is_connected else '○'}"
