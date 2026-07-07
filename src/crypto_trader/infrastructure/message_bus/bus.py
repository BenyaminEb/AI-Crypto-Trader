"""Event Bus — the central nervous system of the application.

The Event Bus distributes canonical market events internally.
It is NOT responsible for persistence, trading, or strategies —
it only distributes events.

Design
------
- In-memory by default.  Interfaces defined so Redis/Kafka/RabbitMQ
  adapters can be plugged in later.
- Publisher publishes events.
- SubscriptionManager manages topic-based subscriptions (wildcards
  supported: ``*`` single-segment, ``**`` multi-segment).
- EventDispatcher fans out events to matching subscribers concurrently.
- Subscriber failures are logged and continue — never crash the bus.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from crypto_trader.infrastructure.message_bus.dispatcher import EventDispatcher
from crypto_trader.infrastructure.message_bus.events import BusEvent
from crypto_trader.infrastructure.message_bus.publisher import (
    EventPublisher,
    InMemoryPublisher,
)
from crypto_trader.infrastructure.message_bus.subscriber import (
    CallbackSubscriber,
    EventSubscriber,
)
from crypto_trader.infrastructure.message_bus.subscription_manager import (
    EventHandler,
    SubscriptionManager,
)

logger = logging.getLogger("crypto_trader.event_bus")


class EventBus:
    """Central event distribution hub.

    Usage::

        bus = EventBus()
        await bus.start()

        # Subscribe with a callback
        async def on_ticker(event: BusEvent) -> None:
            print(event)

        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", on_ticker)

        # Publish an event
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)

        # Shutdown cleanly
        await bus.shutdown()
    """

    def __init__(
        self,
        publisher: EventPublisher | None = None,
        subscription_manager: SubscriptionManager | None = None,
        dispatcher: EventDispatcher | None = None,
    ) -> None:
        self._subscription_manager = subscription_manager or SubscriptionManager()
        self._dispatcher = dispatcher or EventDispatcher(self._subscription_manager)
        self._publisher = publisher or InMemoryPublisher(self._dispatcher)
        self._subscribers: list[EventSubscriber] = []

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Start the event bus.

        Initialises the publisher and registers any previously
        added subscribers.
        """
        await self._publisher.start()
        for subscriber in self._subscribers:
            for topic in subscriber.topics:
                self._subscription_manager.subscribe(topic, subscriber.handle)
        logger.info(
            "Event bus started with %d subscribers",
            self._subscription_manager.subscriber_count,
        )

    async def shutdown(self, timeout: float = 5.0) -> None:
        """Gracefully shut down the event bus.

        Stops accepting new events and waits for in-flight dispatches.
        """
        await self._publisher.close()
        await self._dispatcher.shutdown(timeout=timeout)
        self._subscribers.clear()
        self._subscription_manager.clear()
        logger.info("Event bus shut down")

    @property
    def is_started(self) -> bool:
        """Return True if the publisher is started."""
        return isinstance(self._publisher, InMemoryPublisher) and (
            getattr(self._publisher, "_started", False)
        )

    # ------------------------------------------------------------------
    # Publishing
    # ------------------------------------------------------------------

    async def publish(self, event: BusEvent, **kwargs: Any) -> None:
        """Publish an event to all matching subscribers."""
        await self._publisher.publish(event, **kwargs)

    # ------------------------------------------------------------------
    # Subscription
    # ------------------------------------------------------------------

    async def subscribe(
        self,
        topic: str,
        handler: EventHandler,
    ) -> Callable[[], None]:
        """Subscribe a handler to a topic.

        Args:
            topic: Topic string. Supports ``*`` and ``**`` wildcards.
                   Example: ``TickerUpdated.toobit.*``
            handler: Async callable receiving the event.

        Returns:
            A callable that unsubscribes the handler when called.
        """
        self._subscription_manager.subscribe(topic, handler)

        def unsubscribe() -> None:
            self._subscription_manager.unsubscribe(topic, handler)

        return unsubscribe

    async def subscribe_subscriber(self, subscriber: EventSubscriber) -> None:
        """Register a full ``EventSubscriber`` object.

        The subscriber's topics are registered immediately if the bus
        is started, or queued until ``start()`` is called.
        """
        self._subscribers.append(subscriber)
        if self.is_started:
            for topic in subscriber.topics:
                self._subscription_manager.subscribe(topic, subscriber.handle)

    async def unsubscribe(self, topic: str, handler: EventHandler) -> bool:
        """Remove a specific handler from a topic.

        Returns True if the handler was found and removed.
        """
        return self._subscription_manager.unsubscribe(topic, handler)

    async def wait_for_completion(self, timeout: float | None = None) -> None:
        """Wait for all in-flight dispatch tasks to complete."""
        await self._dispatcher.wait_for_completion(timeout=timeout)

    @property
    def subscriber_count(self) -> int:
        """Return total number of registered handler subscriptions."""
        return self._subscription_manager.subscriber_count
