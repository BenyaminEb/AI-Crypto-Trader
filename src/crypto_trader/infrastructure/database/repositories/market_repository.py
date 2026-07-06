"""SQLAlchemy implementation of MarketRepository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from crypto_trader.domain.market.entities import Exchange, Symbol, SymbolId
from crypto_trader.domain.market.repository import MarketRepository
from crypto_trader.domain.market.value_objects import ExchangeType, SymbolCode
from crypto_trader.infrastructure.database.repositories.base import SqlAlchemyRepository

# Import tables at runtime to avoid circular imports
from crypto_trader.infrastructure.database.tables import (
    exchange_table,
    symbol_table,
)


class SqlAlchemyMarketRepository(SqlAlchemyRepository[Symbol, SymbolId], MarketRepository):
    """Market repository backed by SQLAlchemy + PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, symbol_table)
        self._session = session

    async def get_by_code(self, code: SymbolCode) -> Symbol | None:
        stmt = select(symbol_table).where(symbol_table.c.code == code.code)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        if row is None:
            return None
        return self._row_to_entity(row)

    async def get_active_symbols(
        self,
        exchange: str | None = None,
    ) -> Sequence[Symbol]:
        stmt = select(symbol_table).where(symbol_table.c.is_active == True)  # noqa: E712
        if exchange:
            stmt = stmt.where(symbol_table.c.exchange_id == exchange)
        result = await self._session.execute(stmt)
        return [self._row_to_entity(row) for row in result.mappings().all()]

    async def get_exchange(self, exchange_id: str) -> Exchange | None:
        stmt = select(exchange_table).where(exchange_table.c.id == exchange_id)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        if row is None:
            return None
        return Exchange(
            name=row["name"],
            exchange_type=ExchangeType[row["exchange_type"]],
            is_testnet=row["is_testnet"],
            is_active=row["is_active"],
            rate_limit=row["rate_limit"],
            exchange_id=str(row["id"]),
        )

    async def list_exchanges(
        self,
        exchange_type: ExchangeType | None = None,
    ) -> Sequence[Exchange]:
        stmt = select(exchange_table)
        if exchange_type:
            stmt = stmt.where(
                exchange_table.c.exchange_type == exchange_type.name
            )
        result = await self._session.execute(stmt)
        rows = result.mappings().all()
        return [
            Exchange(
                name=row["name"],
                exchange_type=ExchangeType[row["exchange_type"]],
                is_testnet=row["is_testnet"],
                is_active=row["is_active"],
                rate_limit=row["rate_limit"],
                exchange_id=str(row["id"]),
            )
            for row in rows
        ]

    async def add_exchange(self, exchange: Exchange) -> None:
        stmt = exchange_table.insert().values(
            id=str(exchange.id),
            name=exchange.name,
            exchange_type=exchange.exchange_type.name,
            is_testnet=exchange.is_testnet,
            is_active=exchange.is_active,
            rate_limit=exchange.rate_limit,
        )
        await self._session.execute(stmt)

    async def search_symbols(
        self,
        query: str,
        limit: int = 20,
    ) -> Sequence[Symbol]:
        pattern = f"%{query.upper()}%"
        stmt = (
            select(symbol_table)
            .where(
                or_(
                    symbol_table.c.code.ilike(pattern),
                    symbol_table.c.base_asset.ilike(pattern),
                    symbol_table.c.quote_asset.ilike(pattern),
                )
            )
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [self._row_to_entity(row) for row in result.mappings().all()]

    def _entity_to_dict(self, entity: Symbol) -> dict:
        return {
            "id": str(entity.id),
            "exchange_id": entity.exchange_id,
            "code": entity.code.code,
            "base_asset": entity.base_asset,
            "quote_asset": entity.quote_asset,
            "price_precision": entity.price_precision,
            "quantity_precision": entity.quantity_precision,
            "min_quantity": entity.min_quantity,
            "max_quantity": entity.max_quantity,
            "min_notional": entity.min_notional,
            "is_active": entity.is_active,
            "status": entity.status,
        }

    def _row_to_entity(self, row: dict) -> Symbol:
        return Symbol(
            code=SymbolCode.from_string(row["code"]),
            exchange_id=str(row["exchange_id"]),
            base_asset=row["base_asset"],
            quote_asset=row["quote_asset"],
            price_precision=row["price_precision"],
            quantity_precision=row["quantity_precision"],
            min_quantity=row["min_quantity"],
            max_quantity=row["max_quantity"],
            min_notional=row["min_notional"],
            is_active=row["is_active"],
            status=row["status"],
            symbol_id=str(row["id"]),
        )
