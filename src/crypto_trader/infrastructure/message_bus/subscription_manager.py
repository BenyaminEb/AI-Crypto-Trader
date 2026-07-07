"""Subscription management for the Event Bus.

Provides topic-based subscription routing with wildcard support.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable, Coroutine
from typing import Any

from crypto_trader.infrastructure.message_bus.events import BusEvent

logger = logging.getLogger("crypto_trader.event_bus")

# Type alias for async event handlers
EventHandler = Callable[[BusEvent], Coroutine[Any, Any, None]]


def _topic_key(event: BusEvent) -> str:
    """Return the routing key for an event.

    Format: ``event_type.exchange.symbol`` (dot-separated segments).
    """
    return f"{event.event_type}.{event.exchange}.{event.symbol}"


def _wildcard_match(pattern: str, key: str) -> bool:
    """Match a wildcard pattern against a dot-separated key.

    Supports:
    - ``*`` matches exactly one segment (any characters except ``.``)
    - ``**`` matches zero or more segments (any characters)

    Examples::

        _wildcard_match("TickerUpdated.*.BTC/USDT", "TickerUpdated.toobit.BTC/USDT")  # True
        _wildcard_match("**.BTC/USDT", "TickerUpdated.toobit.BTC/USDT")  # True
        _wildcard_match("**", "TickerUpdated.toobit.BTC/USDT")  # True
        _wildcard_match("TickerUpdated.**", "TickerUpdated.toobit.BTC/USDT")  # True
        _wildcard_match("OrderBookUpdated.**", "TickerUpdated.toobit.BTC/USDT")  # False
    """
    pattern_parts = pattern.split(".")
    key_parts = key.split(".")

    pi = 0
    ki = 0

    while pi < len(pattern_parts) and ki < len(key_parts):
        p = pattern_parts[pi]

        if p == "**":
            # Try to match the rest of the pattern against any suffix of key
            remaining_pattern = pattern_parts[pi + 1 :]
            remaining_key = key_parts[ki:]
            for k in range(len(remaining_key) + 1):
                if _match_parts(remaining_pattern, remaining_key[k:]):
                    return True
            return False
        elif p == "*":
            # Match exactly one segment
            ki += 1
            pi += 1
        else:
            # Literal match
            if p != key_parts[ki]:
                return False
            ki += 1
            pi += 1

    # Both should be exhausted
    return pi == len(pattern_parts) and ki == len(key_parts)


def _match_parts(patterns: list[str], keys: list[str]) -> bool:
    """Match remaining pattern parts against remaining key parts."""
    pi = 0
    ki = 0
    while pi < len(patterns) and ki < len(keys):
        p = patterns[pi]
        if p == "**":
            remaining = patterns[pi + 1 :]
            for k in range(len(keys) - ki + 1):
                if _match_parts(remaining, keys[ki + k :]):
                    return True
            return False
        elif p == "*":
            ki += 1
            pi += 1
        else:
            if p != keys[ki]:
                return False
            ki += 1
            pi += 1
    return pi == len(patterns) and ki == len(keys)


class SubscriptionManager:
    """Manages topic-based subscriptions with wildcard support.

    Thread-safe when used from a single event-loop context
    (no locking needed for asyncio single-threaded usage).
    """

    def __init__(self) -> None:
        self._exact: dict[str, list[EventHandler]] = defaultdict(list)
        self._wildcard: list[tuple[str, EventHandler]] = []

    def subscribe(self, topic: str, handler: EventHandler) -> None:
        """Subscribe a handler to a topic.

        Args:
            topic: Subscription topic.  Supports ``*`` (single-segment)
                   and ``**`` (multi-segment) wildcards.
                   Example: ``TickerUpdated.toobit.*``
                   Example: ``**`` (all events)
            handler: Async callable receiving the event.
        """
        if "*" in topic or "**" in topic:
            self._wildcard.append((topic, handler))
            logger.debug("Subscribed wildcard handler to %s", topic)
        else:
            self._exact[topic].append(handler)
            logger.debug("Subscribed handler to exact topic %s", topic)

    def unsubscribe(self, topic: str, handler: EventHandler) -> bool:
        """Remove a handler subscription.

        Returns True if the handler was found and removed.
        """
        if "*" in topic or "**" in topic:
            for i, (t, h) in enumerate(self._wildcard):
                if t == topic and h is handler:
                    self._wildcard.pop(i)
                    logger.debug("Unsubscribed wildcard handler from %s", topic)
                    return True
        else:
            handlers = self._exact.get(topic)
            if handlers and handler in handlers:
                handlers.remove(handler)
                if not handlers:
                    del self._exact[topic]
                logger.debug("Unsubscribed handler from exact topic %s", topic)
                return True
        return False

    def get_subscribers(self, event: BusEvent) -> list[EventHandler]:
        """Return all handlers that should receive this event.

        Checks exact matches first, then wildcard patterns.
        """
        key = _topic_key(event)
        handlers: list[EventHandler] = []

        # Exact match
        exact = self._exact.get(key)
        if exact:
            handlers.extend(exact)

        # Wildcard pattern matching
        for pattern, handler in self._wildcard:
            if _wildcard_match(pattern, key):
                handlers.append(handler)

        return handlers

    @property
    def subscriber_count(self) -> int:
        """Return total number of registered handler subscriptions."""
        exact_count = sum(len(h) for h in self._exact.values())
        return exact_count + len(self._wildcard)

    def clear(self) -> None:
        """Remove all subscriptions."""
        self._exact.clear()
        self._wildcard.clear()
        logger.debug("All subscriptions cleared")
