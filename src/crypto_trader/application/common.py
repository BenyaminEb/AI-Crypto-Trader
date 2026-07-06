"""Common application layer primitives.

Base classes for use cases, application services, and DTOs.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

from crypto_trader.domain.common.repository import UnitOfWork

T = TypeVar("T")


class DTO(BaseModel):
    """Base class for Data Transfer Objects.

    Uses Pydantic for validation and serialization.
    All API responses should use DTOs.
    """

    model_config = ConfigDict(from_attributes=True)


@dataclass
class UseCaseResult(Generic[T]):
    """Standardized result wrapper for use cases."""

    success: bool = True
    data: T | None = None
    error: str | None = None
    error_code: str | None = None


class UseCase(abc.ABC):
    """Single-action use case (Command/Query pattern).

    A use case represents one business operation.
    It is stateless and receives all dependencies through
    its constructor or method parameters.
    """

    @abc.abstractmethod
    async def execute(self, **kwargs) -> UseCaseResult: ...


class ApplicationService(abc.ABC):
    """Longer-lived application service with multiple operations.

    Services coordinate across multiple aggregates and
    bounded contexts. They receive repositories and
    infrastructure through dependency injection.
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    @property
    def uow(self) -> UnitOfWork:
        return self._uow
