"""Event subscriber interface and in-memory implementations.

Defines the abstract ``EventSubscriber`` protocol and provides
convenient handler wrappers for common patterns.
"""
from __future__ import annotations

import abc
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from crypto_trader.infrastructure.message_bus.events import BusEvent
from crypto_trader.infrastructure.message_bus.subscription_manager import (
    EventHandler,
)

logger = logging.getLogger("crypto_trader.event_bus")


class EventSubscriber(abc.ABC):
    """Abstract subscriber that can register with the Event Bus.

    Implementations define which events they handle and provide
    a ``handle`` method.
    """

    @property
    @abc.abstractmethod
    def topics(self) -> list[str]:
        """Return the list of topics this subscriber is interested in."""
        ...

    @abc.abstractmethod
    async def handle(self, event: BusEvent) -> None:
        """Process a received event.

        Must be safe to call concurrently.
        Implementations should catch their own recoverable errors.
        The bus wraps this in a global try/except as a safety net.
        """
        ...


class CallbackSubscriber(EventSubscriber):
    """Wraps a plain async callback as an EventSubscriber.

    Useful for one-off subscriptions or inline handlers.
    """

    def __init__(
        self,
        topics: list[str],
        callback: EventHandler,
        name: str = "",
    ) -> None:
        self._topics = topics
        self._callback = callback
        self._name = name or getattr(callback, "__name__", "callback")

    @property
    def topics(self) -> list[str]:
        return self._topics

    async def handle(self, event: BusEvent) -> None:
        await self._callback(event)

    def __repr__(self) -> str:
        return f"CallbackSubscriber(name={self._name}, topics={self._topics})"
