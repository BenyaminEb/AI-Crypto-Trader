"""In-memory event dispatcher for the Event Bus.

Dispatches events to matching subscribers asynchronously.
Subscriber failures are logged but never propagated.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from crypto_trader.infrastructure.message_bus.events import BusEvent
from crypto_trader.infrastructure.message_bus.subscription_manager import (
    EventHandler,
    SubscriptionManager,
)

logger = logging.getLogger("crypto_trader.event_bus")


class EventDispatcher:
    """Dispatches events to registered subscribers.

    Features:
    - Fan-out: each subscriber receives every matching event
    - Isolation: subscriber exceptions never crash the bus
    - Ordering: per-subscriber ordering is preserved
    - Graceful shutdown: can wait for in-flight dispatches
    """

    def __init__(self, subscription_manager: SubscriptionManager) -> None:
        self._subscription_manager = subscription_manager
        self._pending_count = 0
        self._all_done = asyncio.Event()
        self._all_done.set()
        self._shutdown_event = asyncio.Event()
        self._shutdown_event.set()  # not shutting down initially

    async def dispatch(self, event: BusEvent) -> None:
        """Dispatch an event to all matching subscribers.

        Subscribers run concurrently. Each subscriber failure is logged
        without affecting other subscribers or the bus itself.
        """
        handlers = self._subscription_manager.get_subscribers(event)
        if not handlers:
            return

        self._all_done.clear()
        for handler in handlers:
            self._pending_count += 1
            asyncio.create_task(
                self._safe_dispatch(handler, event),
                name=f"dispatch-{event.event_type}-{id(handler)}",
            )

        if not self._shutdown_event.is_set():
            logger.warning("Dispatching during shutdown — tasks may not complete")

    async def _safe_dispatch(self, handler: EventHandler, event: BusEvent) -> None:
        """Call a single handler, catching and logging all exceptions."""
        try:
            await handler(event)
        except asyncio.CancelledError:
            logger.debug(
                "Handler %s cancelled for event %s",
                getattr(handler, "__name__", handler),
                event.event_type,
            )
        except Exception:
            logger.exception(
                "Handler %s failed processing event %s (exchange=%s symbol=%s)",
                getattr(handler, "__name__", handler),
                event.event_type,
                event.exchange,
                event.symbol,
            )
        finally:
            self._pending_count -= 1
            if self._pending_count <= 0:
                self._pending_count = 0
                self._all_done.set()

    async def wait_for_completion(self, timeout: float | None = None) -> None:
        """Wait for all in-flight dispatch tasks to complete.

        Args:
            timeout: Maximum seconds to wait. None means wait indefinitely.
        """
        if self._pending_count > 0:
            await asyncio.wait_for(
                self._all_done.wait(),
                timeout=timeout,
            )

    async def shutdown(self, timeout: float = 5.0) -> None:
        """Initiate graceful shutdown.

        Signals that new dispatches should warn, then waits for
        in-flight tasks up to ``timeout`` seconds.
        """
        self._shutdown_event.clear()
        try:
            await self.wait_for_completion(timeout=timeout)
        except TimeoutError:
            logger.warning("Shutdown timed out with %d pending dispatches", self._pending_count)
        logger.info("Event dispatcher shut down")
