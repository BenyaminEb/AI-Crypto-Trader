"""Domain layer — the heart of the trading platform.

This package contains all domain entities, value objects, aggregates,
domain events, and repository interfaces organized by bounded context.

Each bounded context is independent and communicates only through
domain events or application-level orchestration.
"""

from crypto_trader.domain.common.base import (
    DomainEntity,
    DomainEvent,
    ValueObject,
    AggregateRoot,
    EntityId,
)

__all__ = [
    "DomainEntity",
    "DomainEvent",
    "ValueObject",
    "AggregateRoot",
    "EntityId",
]
