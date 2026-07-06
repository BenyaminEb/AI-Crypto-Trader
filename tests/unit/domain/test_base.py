"""Tests for common domain base classes."""

from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.domain.common.base import (
    AggregateRoot,
    DomainEntity,
    DomainEvent,
    EntityId,
    ValueObject,
)
from crypto_trader.domain.common.exceptions import (
    BusinessRuleViolationError,
    DomainValidationError,
    EntityNotFoundError,
)


class TestEntityId:
    """Tests for EntityId value object."""

    def test_creation_with_default_generates_ulid(self) -> None:
        """Should create a valid ULID when no value is provided."""
        entity_id = EntityId()
        assert entity_id.value is not None
        assert len(entity_id.value) == 26  # ULID length

    def test_creation_with_value(self) -> None:
        """Should preserve the provided value."""
        entity_id = EntityId("test-id-123")
        assert entity_id.value == "test-id-123"

    def test_equality(self) -> None:
        """Two IDs with the same value should be equal."""
        id1 = EntityId("same-id")
        id2 = EntityId("same-id")
        assert id1 == id2

    def test_inequality(self) -> None:
        """Two IDs with different values should not be equal."""
        id1 = EntityId("id-1")
        id2 = EntityId("id-2")
        assert id1 != id2

    def test_hash(self) -> None:
        """IDs should be hashable (for sets, dicts)."""
        id_set = {EntityId("a"), EntityId("b"), EntityId("a")}
        assert len(id_set) == 2


class ValueObjectImpl(ValueObject):
    """Concrete value object for testing."""
    def __init__(self, x: int, y: str) -> None:
        self.x = x
        self.y = y


class TestValueObject:
    """Tests for ValueObject base class."""

    def test_equality_by_value(self) -> None:
        """Two value objects with same attributes should be equal."""
        v1 = ValueObjectImpl(1, "hello")
        v2 = ValueObjectImpl(1, "hello")
        assert v1 == v2

    def test_inequality_by_value(self) -> None:
        """Two value objects with different attributes should not be equal."""
        v1 = ValueObjectImpl(1, "hello")
        v2 = ValueObjectImpl(2, "hello")
        assert v1 != v2


class TestDomainEvent:
    """Tests for DomainEvent base class."""

    def test_creation_sets_event_type(self) -> None:
        """Should automatically set event_type from class name."""
        class TestEvent(DomainEvent):
            pass

        event = TestEvent()
        assert event.event_type == "TestEvent"

    def test_creation_sets_timestamp(self) -> None:
        """Should set occurred_at to current time."""
        event = DomainEvent()
        assert event.occurred_at is not None


class TestDomainException:
    """Tests for domain exceptions."""

    def test_entity_not_found(self) -> None:
        """Should format a proper error message."""
        exc = EntityNotFoundError("Order", "123")
        assert "Order" in str(exc)
        assert "123" in str(exc)
        assert exc.code == "ENTITY_NOT_FOUND"

    def test_business_rule_violation(self) -> None:
        """Should include rule name in message."""
        exc = BusinessRuleViolationError("MIN_ORDER_SIZE", "Minimum order is $10")
        assert "MIN_ORDER_SIZE" in str(exc)
        assert exc.code == "BUSINESS_RULE_VIOLATION"

    def test_domain_validation_error(self) -> None:
        """Should include field name when provided."""
        exc = DomainValidationError("Invalid price", field="price")
        assert exc.field == "price"
