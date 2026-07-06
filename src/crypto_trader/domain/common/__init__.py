"""Common domain primitives: base classes, repository interfaces, and exceptions."""

from crypto_trader.domain.common.base import (
    DomainEntity,
    DomainEvent,
    ValueObject,
    AggregateRoot,
    EntityId,
)
from crypto_trader.domain.common.exceptions import (
    DomainError,
    EntityNotFoundError,
    DomainValidationError,
    BusinessRuleViolationError,
)
from crypto_trader.domain.common.repository import (
    Repository,
    UnitOfWork,
)

__all__ = [
    "DomainEntity",
    "DomainEvent",
    "ValueObject",
    "AggregateRoot",
    "EntityId",
    "DomainError",
    "EntityNotFoundError",
    "DomainValidationError",
    "BusinessRuleViolationError",
    "Repository",
    "UnitOfWork",
]
