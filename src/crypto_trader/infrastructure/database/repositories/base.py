"""Base SQLAlchemy repository implementation.

Provides common CRUD operations that specialized
repositories extend.
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from sqlalchemy import Table, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from crypto_trader.domain.common.base import AggregateRoot, EntityId
from crypto_trader.domain.common.exceptions import EntityNotFoundError
from crypto_trader.domain.common.repository import Repository

T = TypeVar("T", bound=AggregateRoot)
I = TypeVar("I", bound=EntityId)


class SqlAlchemyRepository(Repository[T, I]):
    """Base SQLAlchemy repository implementation."""

    def __init__(self, session: AsyncSession, table: Table) -> None:
        self._session = session
        self._table = table

    async def get(self, id: I) -> T:
        entity = await self.get_or_none(id)
        if entity is None:
            raise EntityNotFoundError(
                entity_type=self._table.name,
                entity_id=str(id),
            )
        return entity

    async def get_or_none(self, id: I) -> T | None:
        stmt = select(self._table).where(self._table.c.id == str(id))
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        if row is None:
            return None
        return self._row_to_entity(row)

    async def add(self, entity: T) -> None:
        data = self._entity_to_dict(entity)
        stmt = self._table.insert().values(**data)
        await self._session.execute(stmt)

    async def update(self, entity: T) -> None:
        data = self._entity_to_dict(entity)
        stmt = (
            self._table.update()
            .where(self._table.c.id == str(entity.id))
            .values(**data)
        )
        await self._session.execute(stmt)

    async def delete(self, entity: T) -> None:
        stmt = self._table.delete().where(self._table.c.id == str(entity.id))
        await self._session.execute(stmt)

    async def exists(self, id: I) -> bool:
        stmt = select(self._table.c.id).where(self._table.c.id == str(id))
        result = await self._session.execute(stmt)
        return result.first() is not None

    async def count(self, **filters: Any) -> int:
        stmt = select(func.count()).select_from(self._table)
        for column, value in filters.items():
            if hasattr(self._table.c, column):
                stmt = stmt.where(getattr(self._table.c, column) == value)
        result = await self._session.execute(stmt)
        return result.scalar_one()

    def _entity_to_dict(self, entity: T) -> dict[str, Any]:
        """Convert a domain entity to a database row dict.

        Override in subclasses for entity-specific mapping.
        """
        raise NotImplementedError

    def _row_to_entity(self, row: dict[str, Any]) -> T:
        """Convert a database row to a domain entity.

        Override in subclasses for entity-specific mapping.
        """
        raise NotImplementedError
