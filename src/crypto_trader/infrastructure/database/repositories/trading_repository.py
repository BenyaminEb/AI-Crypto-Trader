"""SQLAlchemy implementation of TradingRepository."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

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
from crypto_trader.domain.trading.repository import TradingRepository
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    PositionStatus,
    StrategyStatus,
    StrategyType,
    TimeInForce,
)
from crypto_trader.infrastructure.database.repositories.base import SqlAlchemyRepository
from crypto_trader.infrastructure.database.tables import (
    order_table,
    position_table,
    strategy_table,
    trade_table,
)


class SqlAlchemyTradingRepository(SqlAlchemyRepository[Order, OrderId], TradingRepository):
    """Trading repository backed by SQLAlchemy + PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, order_table)
        self._session = session

    # ── Order queries ────────────────────────────────────────────

    async def get_order_by_exchange_id(
        self, exchange_order_id: str
    ) -> Order | None:
        stmt = select(order_table).where(
            order_table.c.exchange_order_id == exchange_order_id
        )
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_order(row) if row else None

    async def get_open_orders(
        self,
        symbol: str | None = None,
        exchange: str | None = None,
    ) -> Sequence[Order]:
        stmt = select(order_table).where(
            order_table.c.status.in_(["PENDING", "NEW", "PARTIALLY_FILLED"])
        )
        if symbol:
            stmt = stmt.where(order_table.c.symbol == symbol)
        if exchange:
            stmt = stmt.where(order_table.c.exchange == exchange)
        stmt = stmt.order_by(order_table.c.created_at.desc())
        result = await self._session.execute(stmt)
        return [self._row_to_order(row) for row in result.mappings().all()]

    async def get_orders_by_strategy(
        self, strategy_id: str, status: OrderStatus | None = None
    ) -> Sequence[Order]:
        stmt = select(order_table).where(
            order_table.c.strategy_id == strategy_id
        )
        if status:
            stmt = stmt.where(order_table.c.status == status.value)
        result = await self._session.execute(stmt)
        return [self._row_to_order(row) for row in result.mappings().all()]

    async def get_orders_by_symbol(
        self,
        symbol: str,
        exchange: str,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Order]:
        stmt = (
            select(order_table)
            .where(
                and_(
                    order_table.c.symbol == symbol,
                    order_table.c.exchange == exchange,
                )
            )
            .order_by(order_table.c.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return [self._row_to_order(row) for row in result.mappings().all()]

    async def count_orders(
        self,
        symbol: str | None = None,
        status: OrderStatus | None = None,
    ) -> int:
        return await self.count(
            symbol=symbol,
            status=status.value if status else None,
        )

    # ── Position queries ─────────────────────────────────────────

    async def get_position(self, position_id: str) -> Position | None:
        stmt = select(position_table).where(position_table.c.id == position_id)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_position(row) if row else None

    async def get_open_positions(
        self,
        symbol: str | None = None,
        exchange: str | None = None,
    ) -> Sequence[Position]:
        stmt = select(position_table).where(
            position_table.c.status == "OPEN"
        )
        if symbol:
            stmt = stmt.where(position_table.c.symbol == symbol)
        if exchange:
            stmt = stmt.where(position_table.c.exchange == exchange)
        result = await self._session.execute(stmt)
        return [self._row_to_position(row) for row in result.mappings().all()]

    async def get_position_for_symbol(
        self,
        symbol: str,
        exchange: str,
    ) -> Position | None:
        stmt = select(position_table).where(
            and_(
                position_table.c.symbol == symbol,
                position_table.c.exchange == exchange,
                position_table.c.status == "OPEN",
            )
        )
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_position(row) if row else None

    async def add_position(self, position: Position) -> None:
        stmt = position_table.insert().values(
            id=str(position.id),
            symbol=position.symbol,
            exchange=position.exchange,
            side=position.side.value,
            status=position.status.value,
            quantity=position.quantity,
            entry_price=position.entry_price,
            current_price=position.current_price,
            leverage=1,
            strategy_id=position.strategy_id,
        )
        await self._session.execute(stmt)

    async def update_position(self, position: Position) -> None:
        stmt = (
            position_table.update()
            .where(position_table.c.id == str(position.id))
            .values(
                status=position.status.value,
                current_price=position.current_price,
                realized_pnl=position.realized_pnl,
                unrealized_pnl=position.unrealized_pnl,
            )
        )
        await self._session.execute(stmt)

    # ── Strategy queries ─────────────────────────────────────────

    async def get_strategy(self, strategy_id: str) -> Strategy | None:
        stmt = select(strategy_table).where(strategy_table.c.id == strategy_id)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_strategy(row) if row else None

    async def get_active_strategies(
        self,
        strategy_type: StrategyType | None = None,
    ) -> Sequence[Strategy]:
        stmt = select(strategy_table).where(
            strategy_table.c.status == StrategyStatus.ACTIVE.value
        )
        if strategy_type:
            stmt = stmt.where(
                strategy_table.c.strategy_type == strategy_type.value
            )
        result = await self._session.execute(stmt)
        return [self._row_to_strategy(row) for row in result.mappings().all()]

    async def add_strategy(self, strategy: Strategy) -> None:
        stmt = strategy_table.insert().values(
            id=str(strategy.id),
            name=strategy.name,
            strategy_type=strategy.strategy_type.value,
            status=strategy.status.value,
            symbols=list(strategy.symbols),
            exchange=strategy.exchange,
            config={},
            parameters=strategy.parameters,
        )
        await self._session.execute(stmt)

    async def update_strategy(self, strategy: Strategy) -> None:
        stmt = (
            strategy_table.update()
            .where(strategy_table.c.id == str(strategy.id))
            .values(
                status=strategy.status.value,
                total_trades=strategy._Strategy__total_trades,  # type: ignore[attr-defined]
                winning_trades=strategy._Strategy__winning_trades,  # type: ignore[attr-defined]
                total_pnl=strategy._Strategy__total_pnl,  # type: ignore[attr-defined]
            )
        )
        await self._session.execute(stmt)

    # ── Trade queries ────────────────────────────────────────────

    async def get_trade(self, trade_id: str) -> Trade | None:
        stmt = select(trade_table).where(trade_table.c.id == trade_id)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_trade(row) if row else None

    async def get_trades_by_order(self, order_id: str) -> Sequence[Trade]:
        stmt = select(trade_table).where(
            trade_table.c.order_id == order_id
        ).order_by(trade_table.c.trade_time.asc())
        result = await self._session.execute(stmt)
        return [self._row_to_trade(row) for row in result.mappings().all()]

    async def get_trades_by_strategy(
        self,
        strategy_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Trade]:
        stmt = (
            select(trade_table)
            .where(trade_table.c.order_id == strategy_id)
            .limit(limit)
            .offset(offset)
            .order_by(trade_table.c.trade_time.desc())
        )
        result = await self._session.execute(stmt)
        return [self._row_to_trade(row) for row in result.mappings().all()]

    async def add_trade(self, trade: Trade) -> None:
        stmt = trade_table.insert().values(
            id=str(trade.id),
            order_id=trade.order_id,
            symbol=trade.symbol,
            exchange=trade._Trade__exchange,  # type: ignore[attr-defined]
            side=trade.side.value,
            price=trade.price,
            quantity=trade.quantity,
            commission=trade._Trade__commission,  # type: ignore[attr-defined]
        )
        await self._session.execute(stmt)

    # ── Row → Entity helpers ─────────────────────────────────────

    def _entity_to_dict(self, entity: Order) -> dict:
        return {
            "id": str(entity.id),
            "exchange_order_id": entity.exchange_order_id,
            "symbol": entity.symbol,
            "exchange": entity.exchange,
            "side": entity.side.value,
            "order_type": entity.order_type.value,
            "quantity": entity.quantity,
            "filled_quantity": entity.filled_quantity,
            "price": entity.price,
            "stop_price": entity.stop_price,
            "time_in_force": entity.time_in_force.value,
            "status": entity.status.value,
            "client_order_id": entity._Order__client_order_id,  # type: ignore[attr-defined]
            "strategy_id": entity.strategy_id,
            "commission": entity._Order__commission,  # type: ignore[attr-defined]
        }

    def _row_to_order(self, row: dict) -> Order:
        return Order(
            symbol=row["symbol"],
            exchange=row["exchange"],
            side=OrderSide(row["side"]),
            order_type=OrderType(row["order_type"]),
            quantity=row["quantity"],
            price=row["price"],
            stop_price=row.get("stop_price"),
            time_in_force=TimeInForce(row["time_in_force"]),
            client_order_id=row.get("client_order_id"),
            strategy_id=str(row["strategy_id"]) if row.get("strategy_id") else None,
            order_id=str(row["id"]),
            exchange_order_id=row.get("exchange_order_id"),
        )

    def _row_to_position(self, row: dict) -> Position:
        return Position(
            symbol=row["symbol"],
            exchange=row["exchange"],
            side=PositionSide(row["side"]),
            quantity=row["quantity"],
            entry_price=row["entry_price"],
            strategy_id=str(row["strategy_id"]) if row.get("strategy_id") else None,
            position_id=str(row["id"]),
        )

    def _row_to_strategy(self, row: dict) -> Strategy:
        return Strategy(
            name=row["name"],
            strategy_type=StrategyType(row["strategy_type"]),
            symbols=row.get("symbols", []),
            exchange=row["exchange"],
            description=row.get("description", ""),
            strategy_id=str(row["id"]),
        )

    def _row_to_trade(self, row: dict) -> Trade:
        return Trade(
            order_id=str(row["order_id"]),
            symbol=row["symbol"],
            exchange=row.get("exchange", ""),
            side=OrderSide(row["side"]),
            price=row["price"],
            quantity=row["quantity"],
            commission=row.get("commission", Decimal("0")),
            trade_id=str(row["id"]),
        )
