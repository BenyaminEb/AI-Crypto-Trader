"""Domain event publisher.

Publishes domain events to registered handlers and
optionally to Redis pub/sub for cross-process delivery.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from crypto_trader.domain.common.base import DomainEvent

logger = logging.getLogger("crypto_trader.event_bus")

EventHandler = Callable[[DomainEvent], Coroutine[Any, Any, None]]


class EventPublisher:
    """Publishes domain events to registered handlers.

    Supports both in-process handlers and Redis pub/sub
    for cross-process event delivery.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = {}

    def register(
        self,
        event_type: str,
        handler: EventHandler,
    ) -> None:
        """Register a handler for a specific event type."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.debug(
            "Registered handler %s for event %s",
            handler.__name__,
            event_type,
        )

    def unregister(self, event_type: str, handler: EventHandler) -> None:
        """Unregister a specific handler."""
        if event_type in self._handlers and handler in self._handlers[event_type]:
            self._handlers[event_type].remove(handler)

    async def publish(self, event: DomainEvent) -> None:
        """Publish an event to all registered handlers."""
        event_type = event.event_type
        handlers = self._handlers.get(event_type, []) + self._handlers.get("*", [])

        if not handlers:
            logger.debug("No handlers registered for event %s", event_type)
            return

        logger.debug("Publishing event %s to %d handlers", event_type, len(handlers))
        for handler in handlers:
            try:
                await handler(event)
            except Exception:
                logger.exception(
                    "Handler %s failed processing event %s",
                    handler.__name__,
                    event_type,
                )

    async def publish_to_redis(self, event: DomainEvent) -> None:
        """Publish event to Redis pub/sub channel."""
        try:
            from crypto_trader.infrastructure.cache.redis_client import get_redis

            redis = await get_redis()
            channel = f"events:{event.event_type}"
            payload = json.dumps(
                {
                    "event_type": event.event_type,
                    "event_id": event.event_id,
                    "aggregate_id": event.aggregate_id,
                    "occurred_at": event.occurred_at.isoformat(),
                },
                default=str,
            )
            await redis.publish(channel, payload)
        except Exception:
            logger.exception("Failed to publish event to Redis")

    def clear_handlers(self) -> None:
        """Remove all registered handlers."""
        self._handlers.clear()
