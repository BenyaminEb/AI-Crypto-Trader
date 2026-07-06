"""Tests for the event bus infrastructure."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from crypto_trader.domain.common.base import DomainEvent
from crypto_trader.infrastructure.message_bus.event_publisher import EventPublisher


class SampleEvent(DomainEvent):
    """Concrete test event."""
    pass


class TestEventPublisher:
    """Tests for EventPublisher."""

    @pytest.mark.asyncio
    async def test_register_and_publish(self) -> None:
        """Should call registered handler when event is published."""
        publisher = EventPublisher()
        handler = AsyncMock()

        publisher.register("SampleEvent", handler)
        event = SampleEvent()

        await publisher.publish(event)

        handler.assert_called_once_with(event)

    @pytest.mark.asyncio
    async def test_multiple_handlers(self) -> None:
        """Should call all registered handlers for an event."""
        publisher = EventPublisher()
        handler1 = AsyncMock()
        handler2 = AsyncMock()

        publisher.register("SampleEvent", handler1)
        publisher.register("SampleEvent", handler2)
        event = SampleEvent()

        await publisher.publish(event)

        handler1.assert_called_once_with(event)
        handler2.assert_called_once_with(event)

    @pytest.mark.asyncio
    async def test_no_handlers_does_not_error(self) -> None:
        """Should not raise when no handlers are registered."""
        publisher = EventPublisher()
        event = DomainEvent()

        # Should not raise
        await publisher.publish(event)

    @pytest.mark.asyncio
    async def test_unregister_handler(self) -> None:
        """Should stop calling an unregistered handler."""
        publisher = EventPublisher()
        handler = AsyncMock()

        publisher.register("SampleEvent", handler)
        publisher.unregister("SampleEvent", handler)
        event = SampleEvent()

        await publisher.publish(event)

        handler.assert_not_called()

    @pytest.mark.asyncio
    async def test_handler_exception_does_not_block(self) -> None:
        """Should continue to other handlers when one fails."""
        publisher = EventPublisher()
        failing_handler = AsyncMock(side_effect=ValueError("Boom"))
        good_handler = AsyncMock()

        publisher.register("SampleEvent", failing_handler)
        publisher.register("SampleEvent", good_handler)
        event = SampleEvent()

        await publisher.publish(event)

        good_handler.assert_called_once()
