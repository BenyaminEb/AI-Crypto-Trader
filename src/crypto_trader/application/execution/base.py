"""Execution layer base protocol and core DTOs.

Defines enums, dataclasses, and the abstract protocol
for the execution subdomain. Every file in this package
imports from here.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any


# ── Modes & Commands ────────────────────────────────────────────────


class ExecutionMode(str, Enum):
    """Which environment the execution client connects to."""

    PAPER = "paper"       # PaperTradingEngine
    SANDBOX = "sandbox"   # Test exchange (no real funds)
    LIVE = "live"         # Real exchange (interface only)


class OrderCommandType(str, Enum):
    """Kind of command the execution layer processes."""

    CREATE = "CREATE"
    CANCEL = "CANCEL"
    MODIFY = "MODIFY"
    CLOSE_POSITION = "CLOSE_POSITION"


class ExecutionState(str, Enum):
    """Order lifecycle state within the execution layer.

    More granular than the exchange-level OrderStatus.
    Tracks the full journey from command to terminal state.
    """

    PENDING = "PENDING"
    VALIDATED = "VALIDATED"
    ROUTED = "ROUTED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


# ── Core DTOs ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class ExecutionCommand:
    """A validated instruction to create / cancel / modify an order.

    Produced by CommandFactory from a strategy Signal.
    Consumed by execution clients.
    """

    command_id: str
    command_type: OrderCommandType
    signal: Any  # Signal
    exchange: str
    symbol: str
    side: Any  # OrderSide
    order_type: Any  # OrderType
    quantity: Decimal
    price: Decimal | None = None
    stop_price: Decimal | None = None
    time_in_force: Any = None  # TimeInForce
    client_order_id: str | None = None
    strategy_id: str | None = None
    parent_command_id: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ExecutionFill:
    """A single fill event within an order's lifecycle."""

    fill_id: str
    order_id: str
    exchange_order_id: str
    symbol: str
    side: Any  # OrderSide
    price: Decimal
    quantity: Decimal
    commission: Decimal = Decimal("0")
    commission_asset: str = ""
    realized_pnl: Decimal = Decimal("0")
    fill_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExecutionOrder:
    """Full order lifecycle record in the execution layer.

    Immutable snapshot — state transitions produce a new record.
    """

    order_id: str
    exchange_order_id: str | None
    exchange: str
    symbol: str
    side: Any  # OrderSide
    order_type: Any  # OrderType
    quantity: Decimal
    price: Decimal | None
    stop_price: Decimal | None
    time_in_force: Any  # TimeInForce
    state: ExecutionState
    filled_quantity: Decimal
    remaining_quantity: Decimal
    average_fill_price: Decimal | None
    cumulative_commission: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    fills: tuple[ExecutionFill, ...]
    client_order_id: str | None
    strategy_id: str | None
    parent_order_id: str | None
    child_order_ids: tuple[str, ...]
    created_at: datetime
    updated_at: datetime
    execution_latency_ms: float


@dataclass(frozen=True)
class PositionRecord:
    """Immutable record of one position's lifetime."""

    position_id: str
    symbol: str
    exchange: str
    side: Any  # PositionSide
    quantity: Decimal
    average_price: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    open_time: datetime
    close_time: datetime | None = None
    status: Any = None  # PositionStatus


@dataclass(frozen=True)
class AccountBalance:
    """An asset balance snapshot."""

    asset: str
    free: Decimal
    locked: Decimal
    total: Decimal


@dataclass
class AccountState:
    """Mutable aggregate of balances and equity for one exchange session."""

    exchange: str
    balances: dict[str, AccountBalance] = field(default_factory=dict)
    margin_used: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")
    total_equity: Decimal = Decimal("0")
