"""Trading domain events.

Events emitted by the trading bounded context when orders,
positions, or strategies change state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.domain.common.base import DomainEvent
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    StrategyType,
)


class OrderPlaced(DomainEvent):
    """Emitted when a new order is placed."""

    def __init__(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: Decimal,
        price: Decimal | None = None,
        strategy_id: str | None = None,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.order_id = order_id
        self.symbol = symbol
        self.exchange = exchange
        self.side = side
        self.order_type = order_type
        self.quantity = quantity
        self.price = price
        self.strategy_id = strategy_id


class OrderFilled(DomainEvent):
    """Emitted when an order is partially or fully filled."""

    def __init__(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        side: OrderSide,
        filled_quantity: Decimal,
        remaining_quantity: Decimal,
        fill_price: Decimal,
        commission: Decimal = Decimal("0"),
        commission_asset: str = "",
        total_filled: Decimal = Decimal("0"),
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.order_id = order_id
        self.symbol = symbol
        self.exchange = exchange
        self.side = side
        self.filled_quantity = filled_quantity
        self.remaining_quantity = remaining_quantity
        self.fill_price = fill_price
        self.commission = commission
        self.commission_asset = commission_asset
        self.total_filled = total_filled


class OrderCancelled(DomainEvent):
    """Emitted when an order is cancelled."""

    def __init__(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        original_quantity: Decimal,
        cancelled_quantity: Decimal,
        reason: str | None = None,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.order_id = order_id
        self.symbol = symbol
        self.exchange = exchange
        self.original_quantity = original_quantity
        self.cancelled_quantity = cancelled_quantity
        self.reason = reason


class OrderRejected(DomainEvent):
    """Emitted when an order is rejected by the exchange."""

    def __init__(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        reason: str,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.order_id = order_id
        self.symbol = symbol
        self.exchange = exchange
        self.reason = reason


class PositionOpened(DomainEvent):
    """Emitted when a new position is opened."""

    def __init__(
        self,
        position_id: str,
        symbol: str,
        exchange: str,
        side: PositionSide,
        quantity: Decimal,
        entry_price: Decimal,
        strategy_id: str | None = None,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.position_id = position_id
        self.symbol = symbol
        self.exchange = exchange
        self.side = side
        self.quantity = quantity
        self.entry_price = entry_price
        self.strategy_id = strategy_id


class PositionClosed(DomainEvent):
    """Emitted when a position is closed."""

    def __init__(
        self,
        position_id: str,
        symbol: str,
        exchange: str,
        side: PositionSide,
        close_price: Decimal,
        realized_pnl: Decimal,
        strategy_id: str | None = None,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.position_id = position_id
        self.symbol = symbol
        self.exchange = exchange
        self.side = side
        self.close_price = close_price
        self.realized_pnl = realized_pnl
        self.strategy_id = strategy_id


class PositionUpdated(DomainEvent):
    """Emitted when a position's mark price/P&L changes."""

    def __init__(
        self,
        position_id: str,
        symbol: str,
        current_price: Decimal,
        unrealized_pnl: Decimal,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.position_id = position_id
        self.symbol = symbol
        self.current_price = current_price
        self.unrealized_pnl = unrealized_pnl


class StrategyStarted(DomainEvent):
    """Emitted when a strategy is started."""

    def __init__(
        self,
        strategy_id: str,
        name: str,
        strategy_type: StrategyType,
        symbols: list[str],
        exchange: str,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.strategy_id = strategy_id
        self.name = name
        self.strategy_type = strategy_type
        self.symbols = symbols
        self.exchange = exchange


class StrategyStopped(DomainEvent):
    """Emitted when a strategy is stopped."""

    def __init__(
        self,
        strategy_id: str,
        name: str,
        reason: str | None = None,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.strategy_id = strategy_id
        self.name = name
        self.reason = reason


class TradeExecuted(DomainEvent):
    """Emitted when a trade is fully executed."""

    def __init__(
        self,
        trade_id: str,
        order_id: str,
        symbol: str,
        exchange: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal,
        commission: Decimal,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.trade_id = trade_id
        self.order_id = order_id
        self.symbol = symbol
        self.exchange = exchange
        self.side = side
        self.quantity = quantity
        self.price = price
        self.commission = commission
