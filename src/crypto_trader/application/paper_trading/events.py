"""Paper trading domain events.

Events emitted by the paper trading engine for
integration with the Event Bus and external consumers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderType,
    PositionSide,
)


@dataclass(frozen=True)
class PaperOrderPlaced:
    """Emitted when a paper order is accepted by the engine."""
    order_id: str
    symbol: str
    exchange: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    price: Decimal | None = None
    strategy_id: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperOrderFilled:
    """Emitted when a paper order fills (partially or fully)."""
    order_id: str
    trade_id: str
    symbol: str
    exchange: str
    side: OrderSide
    fill_price: Decimal
    fill_quantity: Decimal
    remaining_quantity: Decimal
    commission: Decimal = Decimal("0")
    slippage: Decimal = Decimal("0")
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperOrderCancelled:
    """Emitted when a paper order is cancelled."""
    order_id: str
    symbol: str
    exchange: str
    cancelled_quantity: Decimal
    reason: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperOrderRejected:
    """Emitted when a paper order is rejected."""
    order_id: str
    symbol: str
    exchange: str
    reason: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperOrderExpired:
    """Emitted when a paper order expires (IOC/FOK not filled)."""
    order_id: str
    symbol: str
    exchange: str
    filled_quantity: Decimal
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperPositionOpened:
    """Emitted when a new simulated position is opened."""
    position_id: str
    symbol: str
    exchange: str
    side: PositionSide
    quantity: Decimal
    entry_price: Decimal
    strategy_id: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperPositionClosed:
    """Emitted when a simulated position is closed."""
    position_id: str
    symbol: str
    exchange: str
    side: PositionSide
    close_price: Decimal
    realized_pnl: Decimal
    strategy_id: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PaperSettlement:
    """Emitted when the engine settles trades (end of day)."""
    account_id: str
    exchange: str
    total_pnl: Decimal
    total_commission: Decimal
    balance_snapshot: dict[str, str]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)
