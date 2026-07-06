"""Repository and Unit of Work abstractions (ports).

These are interfaces (protocols/ABCs) defined in the domain layer.
Concrete implementations live in the infrastructure layer.
This dependency inversion keeps the domain pure.
"""

from __future__ import annotations

import abc
from collections.abc import AsyncIterator
from typing import Generic, Protocol, TypeVar

from crypto_trader.domain.common.base import AggregateRoot, EntityId

T = TypeVar("T", bound=AggregateRoot)
I = TypeVar("I", bound=EntityId)


class Repository(abc.ABC, Generic[T, I]):
    """Abstract repository for aggregate persistence.

    Repositories mediate between the domain model and data mapping.
    They act like collections in memory.
    """

    @abc.abstractmethod
    async def get(self, id: I) -> T: ...

    @abc.abstractmethod
    async def get_or_none(self, id: I) -> T | None: ...

    @abc.abstractmethod
    async def add(self, entity: T) -> None: ...

    @abc.abstractmethod
    async def update(self, entity: T) -> None: ...

    @abc.abstractmethod
    async def delete(self, entity: T) -> None: ...

    @abc.abstractmethod
    async def exists(self, id: I) -> bool: ...

    @abc.abstractmethod
    async def count(self, **filters) -> int: ...


class UnitOfWork(abc.ABC):
    """Unit of Work pattern for transactional consistency.

    Coordinates the writing of changes to the database,
    publishing domain events after successful commits.
    """

    @abc.abstractmethod
    async def __aenter__(self) -> UnitOfWork: ...

    @abc.abstractmethod
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None: ...

    @abc.abstractmethod
    async def commit(self) -> None: ...

    @abc.abstractmethod
    async def rollback(self) -> None: ...

    @property
    @abc.abstractmethod
    def market_repository(self): ...

    @property
    @abc.abstractmethod
    def trading_repository(self): ...

    @property
    @abc.abstractmethod
    def portfolio_repository(self): ...

    @property
    @abc.abstractmethod
    def account_repository(self): ...
