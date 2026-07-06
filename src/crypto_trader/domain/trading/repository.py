"""Trading repository port (interface).

Defines the persistence contract for trading aggregates.
"""

from __future__ import annotations

import abc
from collections.abc import Sequence
from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.domain.common.repository import Repository
from crypto_trader.domain.trading.entities import (
    Order,
    OrderId,
    Position,
    PositionId,
    Strategy,
    StrategyId,
    Trade,
    TradeId,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    PositionSide,
    PositionStatus,
    StrategyStatus,
    StrategyType,
)


class TradingRepository(Repository[Order, OrderId]):
    """Repository interface for trading operations."""

    # ── Order queries ──────────────────────────────────────────────
    @abc.abstractmethod
    async def get_order_by_exchange_id(
        self, exchange_order_id: str
    ) -> Order | None: ...

    @abc.abstractmethod
    async def get_open_orders(
        self,
        symbol: str | None = None,
        exchange: str | None = None,
    ) -> Sequence[Order]: ...

    @abc.abstractmethod
    async def get_orders_by_strategy(
        self, strategy_id: str, status: OrderStatus | None = None
    ) -> Sequence[Order]: ...

    @abc.abstractmethod
    async def get_orders_by_symbol(
        self,
        symbol: str,
        exchange: str,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Order]: ...

    @abc.abstractmethod
    async def count_orders(
        self,
        symbol: str | None = None,
        status: OrderStatus | None = None,
    ) -> int: ...

    # ── Position queries ───────────────────────────────────────────
    @abc.abstractmethod
    async def get_position(self, position_id: str) -> Position | None: ...

    @abc.abstractmethod
    async def get_open_positions(
        self,
        symbol: str | None = None,
        exchange: str | None = None,
    ) -> Sequence[Position]: ...

    @abc.abstractmethod
    async def get_position_for_symbol(
        self,
        symbol: str,
        exchange: str,
    ) -> Position | None: ...

    @abc.abstractmethod
    async def add_position(self, position: Position) -> None: ...

    @abc.abstractmethod
    async def update_position(self, position: Position) -> None: ...

    # ── Strategy queries ───────────────────────────────────────────
    @abc.abstractmethod
    async def get_strategy(self, strategy_id: str) -> Strategy | None: ...

    @abc.abstractmethod
    async def get_active_strategies(
        self,
        strategy_type: StrategyType | None = None,
    ) -> Sequence[Strategy]: ...

    @abc.abstractmethod
    async def add_strategy(self, strategy: Strategy) -> None: ...

    @abc.abstractmethod
    async def update_strategy(self, strategy: Strategy) -> None: ...

    # ── Trade queries ──────────────────────────────────────────────
    @abc.abstractmethod
    async def get_trade(self, trade_id: str) -> Trade | None: ...

    @abc.abstractmethod
    async def get_trades_by_order(
        self, order_id: str
    ) -> Sequence[Trade]: ...

    @abc.abstractmethod
    async def get_trades_by_strategy(
        self,
        strategy_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Trade]: ...

    @abc.abstractmethod
    async def add_trade(self, trade: Trade) -> None: ...
