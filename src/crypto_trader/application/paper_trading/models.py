"""Paper trading data models.

PaperOrder, PaperTrade, PaperExecutionReport, PaperAccount —
immutable records for simulated order lifecycle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)


@dataclass(frozen=True)
class PaperOrder:
    """A simulated order in the paper trading engine.

    Immutable once placed. State transitions tracked via
    PaperExecutionReport events, not mutation.
    """

    order_id: str
    symbol: str
    exchange: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    price: Decimal | None = None
    stop_price: Decimal | None = None
    time_in_force: TimeInForce = TimeInForce.GTC
    client_order_id: str | None = None
    strategy_id: str | None = None
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: Decimal = Decimal("0")
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def remaining_quantity(self) -> Decimal:
        return self.quantity - self.filled_quantity

    @property
    def is_open(self) -> bool:
        return self.status in {
            OrderStatus.PENDING,
            OrderStatus.NEW,
            OrderStatus.PARTIALLY_FILLED,
        }

    @property
    def is_finalized(self) -> bool:
        return self.status in {
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
            OrderStatus.EXPIRED,
        }


@dataclass(frozen=True)
class PaperTrade:
    """A single fill event in the paper engine.

    One order may produce multiple PaperTrades (partial fills).
    """

    trade_id: str
    order_id: str
    symbol: str
    exchange: str
    side: OrderSide
    price: Decimal
    quantity: Decimal
    commission: Decimal = Decimal("0")
    commission_asset: str = ""
    slippage: Decimal = Decimal("0")
    trade_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def value(self) -> Decimal:
        return self.price * self.quantity


@dataclass(frozen=True)
class PaperExecutionReport:
    """Report produced after processing a simulated fill.

    Maps to the lifecycle of one PaperOrder.
    """

    order_id: str
    symbol: str
    exchange: str
    side: OrderSide
    order_type: OrderType
    status: OrderStatus
    filled_quantity: Decimal
    remaining_quantity: Decimal
    last_filled_price: Decimal | None = None
    last_filled_quantity: Decimal | None = None
    cumulative_commission: Decimal = Decimal("0")
    reject_reason: str | None = None
    execution_time: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class PaperAccount:
    """Simulated account balance for paper trading.

    Mutable — balances change as orders fill.
    """

    account_id: str
    exchange: str
    balances: dict[str, Decimal] = field(default_factory=dict)
    initial_capital: Decimal = Decimal("100000")
    currency: str = "USDT"

    def __post_init__(self) -> None:
        if self.currency not in self.balances:
            self.balances[self.currency] = self.initial_capital

    @property
    def total_equity(self) -> Decimal:
        return sum(self.balances.values(), Decimal("0"))

    def free_balance(self, asset: str | None = None) -> Decimal:
        target = asset or self.currency
        return self.balances.get(target, Decimal("0"))

    def has_sufficient_balance(self, asset: str, amount: Decimal) -> bool:
        return self.balances.get(asset, Decimal("0")) >= amount

    def debit(self, asset: str, amount: Decimal) -> None:
        """Deduct from balance. Raises if insufficient."""
        current = self.balances.get(asset, Decimal("0"))
        if current < amount:
            raise ValueError(
                f"Insufficient {asset}: have {current}, need {amount}"
            )
        self.balances[asset] = current - amount

    def credit(self, asset: str, amount: Decimal) -> None:
        """Add to balance."""
        self.balances[asset] = self.balances.get(asset, Decimal("0")) + amount

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "exchange": self.exchange,
            "balances": {k: str(v) for k, v in self.balances.items()},
            "total_equity": str(self.total_equity),
        }
