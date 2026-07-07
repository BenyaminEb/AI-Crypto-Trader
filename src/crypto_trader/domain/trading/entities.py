"""Trading domain entities and aggregates.

Contains the core trading models for order management,
position tracking, and strategy execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.common.base import AggregateRoot, EntityId
from crypto_trader.domain.trading.value_objects import (
    OrderPrice,
    OrderQuantity,
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    PositionStatus,
    StopPrice,
    StrategyStatus,
    StrategyType,
    TimeInForce,
)


class OrderId(EntityId):
    """Identifier for an order."""
    pass


class PositionId(EntityId):
    """Identifier for a position."""
    pass


class StrategyId(EntityId):
    """Identifier for a trading strategy."""
    pass


class TradeId(EntityId):
    """Identifier for an executed trade."""
    pass


class Order(AggregateRoot):
    """A trading order placed on an exchange.

    This is the central aggregate root for order management.
    It enforces the lifecycle of an order through its states.
    """

    __slots__ = (
        "_id",
        "_exchange_order_id",
        "_symbol",
        "_exchange",
        "_side",
        "_order_type",
        "_quantity",
        "_filled_quantity",
        "_price",
        "_stop_price",
        "_time_in_force",
        "_status",
        "_client_order_id",
        "_strategy_id",
        "_commission",
        "_commission_asset",
        "_created_at",
        "_updated_at",
        "_filled_at",
        "_cancelled_at",
        "_reason",
    )

    def __init__(
        self,
        symbol: str,
        exchange: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: Decimal,
        price: Decimal | None = None,
        stop_price: Decimal | None = None,
        time_in_force: TimeInForce = TimeInForce.GTC,
        client_order_id: str | None = None,
        strategy_id: str | None = None,
        order_id: str | None = None,
        exchange_order_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = OrderId(order_id)
        self._exchange_order_id = exchange_order_id
        self._symbol = symbol
        self._exchange = exchange
        self._side = side
        self._order_type = order_type
        self._quantity = OrderQuantity(quantity)
        self._filled_quantity = Decimal("0")
        self._price = OrderPrice(price) if price is not None else None
        self._stop_price = StopPrice(stop_price) if stop_price is not None else None
        self._time_in_force = time_in_force
        self._status = OrderStatus.PENDING
        self._client_order_id = client_order_id
        self._strategy_id = strategy_id
        self._commission = Decimal("0")
        self._commission_asset = ""
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)
        self._filled_at = None
        self._cancelled_at = None
        self._reason = None

    @property
    def id(self) -> OrderId:
        return self._id

    @property
    def exchange_order_id(self) -> str | None:
        return self._exchange_order_id

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def side(self) -> OrderSide:
        return self._side

    @property
    def order_type(self) -> OrderType:
        return self._order_type

    @property
    def quantity(self) -> Decimal:
        return self._quantity.value

    @property
    def filled_quantity(self) -> Decimal:
        return self._filled_quantity

    @property
    def remaining_quantity(self) -> Decimal:
        return self._quantity.value - self._filled_quantity

    @property
    def price(self) -> Decimal | None:
        return self._price.value if self._price else None

    @property
    def stop_price(self) -> Decimal | None:
        return self._stop_price.value if self._stop_price else None

    @property
    def time_in_force(self) -> TimeInForce:
        return self._time_in_force

    @property
    def status(self) -> OrderStatus:
        return self._status

    @property
    def strategy_id(self) -> str | None:
        return self._strategy_id

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def is_open(self) -> bool:
        return self._status in {
            OrderStatus.NEW,
            OrderStatus.PENDING,
            OrderStatus.PARTIALLY_FILLED,
        }

    @property
    def is_finalized(self) -> bool:
        return self._status in {
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
            OrderStatus.EXPIRED,
        }

    def fill(self, filled_quantity: Decimal) -> None:
        """Fill the order partially or completely."""
        new_filled = self._filled_quantity + filled_quantity
        if new_filled > self._quantity.value:
            raise ValueError("Cannot fill more than ordered quantity")

        self._filled_quantity = new_filled
        self._status = (
            OrderStatus.FILLED
            if new_filled >= self._quantity.value
            else OrderStatus.PARTIALLY_FILLED
        )
        self._updated_at = datetime.now(timezone.utc)
        if self._status == OrderStatus.FILLED:
            self._filled_at = datetime.now(timezone.utc)

    def cancel(self, reason: str | None = None) -> None:
        """Cancel the order."""
        if self.is_finalized:
            raise ValueError(f"Cannot cancel order in status {self._status}")
        self._status = OrderStatus.CANCELLED
        self._cancelled_at = datetime.now(timezone.utc)
        self._reason = reason
        self._updated_at = datetime.now(timezone.utc)

    def reject(self, reason: str) -> None:
        """Reject the order."""
        self._status = OrderStatus.REJECTED
        self._reason = reason
        self._updated_at = datetime.now(timezone.utc)

    def set_exchange_id(self, exchange_order_id: str) -> None:
        """Set the exchange-assigned order ID after submission."""
        self._exchange_order_id = exchange_order_id
        if self._status == OrderStatus.PENDING:
            self._status = OrderStatus.NEW
        self._updated_at = datetime.now(timezone.utc)


class Position(AggregateRoot):
    """An open or closed trading position.

    Tracks the lifecycle of a position from opening to closing,
    including realized and unrealized P&L.
    """

    __slots__ = (
        "_id",
        "_symbol",
        "_exchange",
        "_side",
        "_status",
        "_quantity",
        "_entry_price",
        "_current_price",
        "_liquidation_price",
        "_realized_pnl",
        "_unrealized_pnl",
        "_margin_used",
        "_leverage",
        "_strategy_id",
        "_opened_at",
        "_closed_at",
        "_updated_at",
    )

    def __init__(
        self,
        symbol: str,
        exchange: str,
        side: PositionSide,
        quantity: Decimal,
        entry_price: Decimal,
        leverage: int = 1,
        strategy_id: str | None = None,
        position_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = PositionId(position_id)
        self._symbol = symbol
        self._exchange = exchange
        self._side = side
        self._status = PositionStatus.OPEN
        self._quantity = quantity
        self._entry_price = entry_price
        self._current_price = entry_price
        self._liquidation_price = Decimal("0")
        self._realized_pnl = Decimal("0")
        self._unrealized_pnl = Decimal("0")
        self._margin_used = Decimal("0")
        self._leverage = leverage
        self._strategy_id = strategy_id
        self._opened_at = datetime.now(timezone.utc)
        self._closed_at = None
        self._updated_at = datetime.now(timezone.utc)

    @property
    def id(self) -> PositionId:
        return self._id

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def side(self) -> PositionSide:
        return self._side

    @property
    def status(self) -> PositionStatus:
        return self._status

    @property
    def quantity(self) -> Decimal:
        return self._quantity

    @property
    def entry_price(self) -> Decimal:
        return self._entry_price

    @property
    def current_price(self) -> Decimal:
        return self._current_price

    @property
    def unrealized_pnl(self) -> Decimal:
        return self._unrealized_pnl

    @property
    def realized_pnl(self) -> Decimal:
        return self._realized_pnl

    @property
    def strategy_id(self) -> str | None:
        return self._strategy_id

    @property
    def is_open(self) -> bool:
        return self._status == PositionStatus.OPEN

    def update_price(self, current_price: Decimal) -> None:
        """Recalculate unrealized P&L from current price."""
        self._current_price = current_price
        if self._side == PositionSide.LONG:
            self._unrealized_pnl = (current_price - self._entry_price) * self._quantity
        else:
            self._unrealized_pnl = (self._entry_price - current_price) * self._quantity
        self._updated_at = datetime.now(timezone.utc)

    def close(self, close_price: Decimal) -> None:
        """Close the position and realize P&L."""
        if self._side == PositionSide.LONG:
            self._realized_pnl = (close_price - self._entry_price) * self._quantity
        else:
            self._realized_pnl = (self._entry_price - close_price) * self._quantity
        self._current_price = close_price
        self._unrealized_pnl = Decimal("0")
        self._status = PositionStatus.CLOSED
        self._closed_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    def liquidate(self, liquidation_price: Decimal) -> None:
        """Liquidate the position."""
        self._liquidation_price = liquidation_price
        self._status = PositionStatus.LIQUIDATED
        self._closed_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)


class Strategy(AggregateRoot):
    """A trading strategy that generates signals and manages orders.

    Acts as an aggregate root for strategy configuration
    and lifecycle management.
    """

    __slots__ = (
        "_id",
        "_name",
        "_description",
        "_strategy_type",
        "_status",
        "_symbols",
        "_exchange",
        "_config",
        "_parameters",
        "_total_trades",
        "_winning_trades",
        "_total_pnl",
        "_max_drawdown",
        "_started_at",
        "_stopped_at",
        "_created_at",
        "_updated_at",
    )

    def __init__(
        self,
        name: str,
        strategy_type: StrategyType,
        symbols: list[str],
        exchange: str,
        config: dict[str, Any] | None = None,
        parameters: dict[str, Any] | None = None,
        description: str = "",
        strategy_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = StrategyId(strategy_id)
        self._name = name
        self._description = description
        self._strategy_type = strategy_type
        self._status = StrategyStatus.DRAFT
        self._symbols = symbols
        self._exchange = exchange
        self._config = config or {}
        self._parameters = parameters or {}
        self._total_trades = 0
        self._winning_trades = 0
        self._total_pnl = Decimal("0")
        self._max_drawdown = Decimal("0")
        self._started_at = None
        self._stopped_at = None
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    @property
    def id(self) -> StrategyId:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def strategy_type(self) -> StrategyType:
        return self._strategy_type

    @property
    def status(self) -> StrategyStatus:
        return self._status

    @property
    def symbols(self) -> list[str]:
        return list(self._symbols)

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def parameters(self) -> dict[str, Any]:
        return dict(self._parameters)

    def start(self) -> None:
        """Start the strategy."""
        self._status = StrategyStatus.ACTIVE
        self._started_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    def pause(self) -> None:
        """Pause the strategy (orders remain)."""
        if self._status != StrategyStatus.ACTIVE:
            raise ValueError(f"Cannot pause strategy in state {self._status}")
        self._status = StrategyStatus.PAUSED
        self._updated_at = datetime.now(timezone.utc)

    def stop(self) -> None:
        """Stop the strategy and cancel all open orders."""
        self._status = StrategyStatus.STOPPED
        self._stopped_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    def record_trade(self, pnl: Decimal, won: bool) -> None:
        """Record a trade result for statistics."""
        self._total_trades += 1
        if won:
            self._winning_trades += 1
        self._total_pnl += pnl
        self._updated_at = datetime.now(timezone.utc)

    @property
    def total_trades(self) -> int:
        return self._total_trades

    @property
    def winning_trades(self) -> int:
        return self._winning_trades

    @property
    def win_rate(self) -> float:
        """Calculate win rate as a percentage."""
        if self._total_trades == 0:
            return 0.0
        return (self._winning_trades / self._total_trades) * 100.0


class Trade:
    """An executed trade (fill) on an exchange.

    Immutable record of an order execution.
    """

    __slots__ = (
        "_id",
        "_order_id",
        "_symbol",
        "_exchange",
        "_side",
        "_price",
        "_quantity",
        "_commission",
        "_commission_asset",
        "_trade_time",
        "_execution_id",
    )

    def __init__(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        side: OrderSide,
        price: Decimal,
        quantity: Decimal,
        commission: Decimal = Decimal("0"),
        commission_asset: str = "",
        execution_id: str | None = None,
        trade_id: str | None = None,
        trade_time: datetime | None = None,
    ) -> None:
        self._id = TradeId(trade_id)
        self._order_id = order_id
        self._symbol = symbol
        self._exchange = exchange
        self._side = side
        self._price = price
        self._quantity = quantity
        self._commission = commission
        self._commission_asset = commission_asset
        self._execution_id = execution_id
        self._trade_time = trade_time or datetime.now(timezone.utc)

    @property
    def id(self) -> TradeId:
        return self._id

    @property
    def order_id(self) -> str:
        return self._order_id

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def side(self) -> OrderSide:
        return self._side

    @property
    def price(self) -> Decimal:
        return self._price

    @property
    def quantity(self) -> Decimal:
        return self._quantity

    @property
    def value(self) -> Decimal:
        return self._price * self._quantity


@dataclass
class ExecutionReport:
    """Report received from the exchange after order processing.

    Maps to exchange-specific execution report messages
    (e.g., Binance ExecutionReport, FIX ExecutionReport).
    """

    order_id: str
    exchange_order_id: str
    symbol: str
    exchange: str
    side: OrderSide
    order_type: OrderType
    status: OrderStatus
    filled_quantity: Decimal
    remaining_quantity: Decimal
    last_filled_price: Decimal | None = None
    last_filled_quantity: Decimal | None = None
    commission: Decimal = Decimal("0")
    commission_asset: str = ""
    trade_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    reject_reason: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
