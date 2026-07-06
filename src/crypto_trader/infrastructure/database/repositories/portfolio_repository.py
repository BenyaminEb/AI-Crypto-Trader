"""SQLAlchemy implementation of PortfolioRepository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from crypto_trader.domain.portfolio.entities import Portfolio, PortfolioId
from crypto_trader.domain.portfolio.repository import PortfolioRepository
from crypto_trader.domain.portfolio.value_objects import AllocationType, RiskTier
from crypto_trader.infrastructure.database.repositories.base import SqlAlchemyRepository
from crypto_trader.infrastructure.database.tables import (
    portfolio_table,
    balance_table,
)


class SqlAlchemyPortfolioRepository(
    SqlAlchemyRepository[Portfolio, PortfolioId],
    PortfolioRepository,
):
    """Portfolio repository backed by SQLAlchemy + PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, portfolio_table)
        self._session = session

    async def get_by_owner(self, owner_id: str) -> Portfolio | None:
        stmt = select(portfolio_table).where(
            portfolio_table.c.owner_id == owner_id
        )
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_entity(row) if row else None

    async def get_active_portfolios(self) -> Sequence[Portfolio]:
        stmt = select(portfolio_table).where(
            portfolio_table.c.is_active == True  # noqa: E712
        )
        result = await self._session.execute(stmt)
        return [self._row_to_entity(row) for row in result.mappings().all()]

    async def update_balance(
        self,
        portfolio_id: str,
        asset: str,
        free: float,
        locked: float,
    ) -> None:
        stmt = (
            balance_table.update()
            .where(
                balance_table.c.portfolio_id == portfolio_id,
                balance_table.c.asset == asset,
            )
            .values(
                free=free,
                locked=locked,
                total=free + locked,
            )
        )
        await self._session.execute(stmt)

    async def get_total_equity(self, portfolio_id: str) -> float:
        stmt = select(portfolio_table.c.total_equity).where(
            portfolio_table.c.id == portfolio_id
        )
        result = await self._session.execute(stmt)
        row = result.one_or_none()
        return float(row[0]) if row else 0.0

    def _entity_to_dict(self, entity: Portfolio) -> dict:
        return {
            "id": str(entity.id),
            "name": entity.name,
            "owner_id": entity.owner_id,
            "total_equity": entity.total_equity,
            "free_collateral": 0,
            "total_margin_used": 0,
            "allocation_type": "EQUAL_WEIGHT",
            "risk_tier": entity.risk_profile.risk_tier.value,
            "is_active": True,
        }

    def _row_to_entity(self, row: dict) -> Portfolio:
        portfolio = Portfolio(
            name=row["name"],
            owner_id=str(row["owner_id"]),
            allocation_type=AllocationType(row.get("allocation_type", "EQUAL_WEIGHT")),
            risk_tier=RiskTier(row.get("risk_tier", "MODERATE")),
            portfolio_id=str(row["id"]),
        )
        # Set computed fields
        portfolio._Portfolio__total_equity = row.get("total_equity", 0)  # type: ignore[attr-defined]
        return portfolio
