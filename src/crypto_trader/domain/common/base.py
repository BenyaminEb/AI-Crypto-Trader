"""Domain-Driven Design base classes.

Provides the foundational building blocks for DDD:
- EntityId: type-safe identifier for domain entities
- ValueObject: immutable, equality-by-value object
- DomainEvent: something meaningful that happened in the domain
- DomainEntity: object with identity (equality by ID)
- AggregateRoot: cluster of entities with consistency boundaries
"""

from __future__ import annotations

import abc
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, ClassVar, Generic, TypeVar

from ulid import ULID

T = TypeVar("T", bound="EntityId")


class EntityId:
    """Type-safe, globally unique identifier for domain entities.

    Uses ULID for globally unique, sortable identifiers.
    """

    __slots__ = ("_value",)

    def __init__(self, value: str | None = None) -> None:
        if value is None:
            self._value = str(ULID())
        else:
            self._value = value

    @property
    def value(self) -> str:
        return self._value

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, EntityId):
            return NotImplemented
        return self._value == other._value

    def __hash__(self) -> int:
        return hash(self._value)

    def __str__(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self._value})"

    @classmethod
    def generate(cls) -> str:
        """Generate a new ULID string."""
        return str(ULID())


@dataclass(frozen=True)
class ValueObject:
    """Immutable object distinguished by its structural value, not identity.

    Two value objects are equal if all their attributes are equal.
    Subclasses should use ``@dataclass(frozen=True)`` or define ``__eq__``.
    """

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, self.__class__):
            return NotImplemented
        return self.__dict__ == other.__dict__

    def __hash__(self) -> int:
        return hash(tuple(sorted(self.__dict__.items())))


class DomainEvent:
    """Something meaningful that happened in the domain.

    Domain events are immutable records of past occurrences.
    They travel across bounded context boundaries.
    """

    __slots__ = ("event_id", "aggregate_id", "occurred_at", "event_type")

    def __init__(
        self,
        aggregate_id: str | None = None,
        event_id: str | None = None,
        occurred_at: datetime | None = None,
    ) -> None:
        self.event_id = event_id or str(ULID())
        self.aggregate_id = aggregate_id or ""
        self.occurred_at = occurred_at or datetime.now(timezone.utc)
        self.event_type = self.__class__.__name__

    def __repr__(self) -> str:
        return (
            f"{self.event_type}(id={self.event_id}, "
            f"aggregate={self.aggregate_id}, "
            f"at={self.occurred_at.isoformat()})"
        )


class DomainEntity(abc.ABC):
    """Object with a persistent identity.

    Two entities are equal if they share the same type and ID,
    regardless of attribute values.
    """

    __slots__ = ()

    @property
    @abc.abstractmethod
    def id(self) -> EntityId: ...

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, self.__class__):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash((self.__class__.__name__, self.id))

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self.id})"


class AggregateRoot(DomainEntity):
    """A cluster of domain objects treated as a single unit.

    Aggregate roots are the entry points for all operations within
    their consistency boundary. They record domain events that are
    published after the aggregate is persisted.
    """

    __slots__ = ("_events",)

    def __init__(self) -> None:
        self._events: list[DomainEvent] = []

    def record_event(self, event: DomainEvent) -> None:
        """Record a domain event to be published after persistence."""
        event.aggregate_id = str(self.id)
        self._events.append(event)

    def pull_events(self) -> list[DomainEvent]:
        """Extract and clear recorded domain events."""
        events = list(self._events)
        self._events.clear()
        return events
