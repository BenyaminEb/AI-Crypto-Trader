"""Event publisher interface and in-memory implementation.

Defines the abstract ``EventPublisher`` protocol that external
broker implementations (Redis, Kafka, RabbitMQ) can implement.

The in-memory publisher delegates to the dispatcher for local delivery.
"""
from __future__ import annotations

import abc
import logging
from typing import Any

from crypto_trader.infrastructure.message_bus.dispatcher import EventDispatcher
from crypto_trader.infrastructure.message_bus.events import BusEvent

logger = logging.getLogger("crypto_trader.event_bus")


class EventPublisher(abc.ABC):
    """Abstract publisher for broadcasting events.

    Implementations handle delivery to subscribers (in-process)
    or to external brokers (Redis, Kafka, RabbitMQ).
    """

    @abc.abstractmethod
    async def publish(self, event: BusEvent, **kwargs: Any) -> None:
        """Publish an event to all subscribers/brokers."""
        ...

    @abc.abstractmethod
    async def start(self) -> None:
        """Initialise the publisher (acquire connections, etc.)."""
        ...

    @abc.abstractmethod
    async def close(self) -> None:
        """Release publisher resources."""
        ...


class InMemoryPublisher(EventPublisher):
    """In-memory event publisher.

    Delivers events synchronously (via asyncio tasks) to the local
    dispatcher. No external broker dependency.
    """

    def __init__(self, dispatcher: EventDispatcher) -> None:
        self._dispatcher = dispatcher
        self._started = False

    async def publish(self, event: BusEvent, **kwargs: Any) -> None:
        """Publish an event to in-process subscribers."""
        if not self._started:
            logger.warning("Publisher not started — event %s dropped", event.event_type)
            return
        await self._dispatcher.dispatch(event)

    async def start(self) -> None:
        """Mark publisher as ready."""
        self._started = True
        logger.debug("In-memory publisher started")

    async def close(self) -> None:
        """Mark publisher as stopped."""
        self._started = False
        logger.debug("In-memory publisher closed")
