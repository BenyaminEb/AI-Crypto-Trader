"""SQLAlchemy Unit of Work implementation.

Coordinates transaction scope and domain event publishing.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from crypto_trader.domain.common.repository import UnitOfWork
from crypto_trader.infrastructure.database.engine import create_session
from crypto_trader.infrastructure.database.repositories.account_repository import (
    SqlAlchemyAccountRepository,
)
from crypto_trader.infrastructure.database.repositories.market_repository import (
    SqlAlchemyMarketRepository,
)
from crypto_trader.infrastructure.database.repositories.portfolio_repository import (
    SqlAlchemyPortfolioRepository,
)
from crypto_trader.infrastructure.database.repositories.trading_repository import (
    SqlAlchemyTradingRepository,
)
from crypto_trader.infrastructure.message_bus.event_publisher import EventPublisher


class SqlAlchemyUnitOfWork(UnitOfWork):
    """Unit of Work backed by SQLAlchemy async sessions.

    Manages transaction lifecycle and publishes domain
    events after successful commits.
    """

    def __init__(
        self,
        event_publisher: EventPublisher | None = None,
    ) -> None:
        self._session: AsyncSession | None = None
        self._event_publisher = event_publisher
        self._repositories: dict[str, Any] = {}

    async def __aenter__(self) -> UnitOfWork:
        self._session = await create_session()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        try:
            if exc_type is not None:
                await self.rollback()
        finally:
            if self._session is not None:
                await self._session.close()
                self._session = None

    async def commit(self) -> None:
        """Commit the transaction and publish domain events."""
        if self._session is None:
            raise RuntimeError("Unit of Work is not started")

        # Collect all events from tracked aggregates before commit
        events: list = []
        for repo in self._repositories.values():
            if hasattr(repo, "tracked_aggregates"):
                for aggregate in repo.tracked_aggregates:  # type: ignore[attr-defined]
                    events.extend(aggregate.pull_events())

        await self._session.commit()

        # Publish events after successful commit
        if self._event_publisher and events:
            for event in events:
                await self._event_publisher.publish(event)

    async def rollback(self) -> None:
        """Rollback the transaction."""
        if self._session is not None:
            await self._session.rollback()

    @property
    def market_repository(self) -> SqlAlchemyMarketRepository:
        if "market" not in self._repositories:
            self._repositories["market"] = SqlAlchemyMarketRepository(
                self._get_session()
            )
        return self._repositories["market"]

    @property
    def trading_repository(self) -> SqlAlchemyTradingRepository:
        if "trading" not in self._repositories:
            self._repositories["trading"] = SqlAlchemyTradingRepository(
                self._get_session()
            )
        return self._repositories["trading"]

    @property
    def portfolio_repository(self) -> SqlAlchemyPortfolioRepository:
        if "portfolio" not in self._repositories:
            self._repositories["portfolio"] = SqlAlchemyPortfolioRepository(
                self._get_session()
            )
        return self._repositories["portfolio"]

    @property
    def account_repository(self) -> SqlAlchemyAccountRepository:
        if "account" not in self._repositories:
            self._repositories["account"] = SqlAlchemyAccountRepository(
                self._get_session()
            )
        return self._repositories["account"]

    def _get_session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError(
                "Unit of Work is not started. Use 'async with unit_of_work:'"
            )
        return self._session
