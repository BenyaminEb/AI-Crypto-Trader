"""Watchdog timer — detects hung or unresponsive components.

If the watchdog is not fed within the timeout window, it expires
and can trigger recovery actions.
"""
from __future__ import annotations

import asyncio
import time


class Watchdog:
    """Timer-based watchdog that expires if not fed periodically.

    Args:
        timeout_seconds: Max time between feed() calls before expiry.
    """

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self._timeout = timeout_seconds
        self._last_feed: float = 0.0
        self._running: bool = False

    async def start(self) -> None:
        """Start the watchdog timer."""
        self._last_feed = time.monotonic()
        self._running = True

    async def stop(self) -> None:
        """Stop the watchdog timer."""
        self._running = False

    def feed(self) -> None:
        """Reset the watchdog timer."""
        self._last_feed = time.monotonic()

    @property
    def is_expired(self) -> bool:
        """Check if the watchdog has expired."""
        if not self._running:
            return False
        return (time.monotonic() - self._last_feed) > self._timeout

    @property
    def time_remaining(self) -> float:
        """Seconds until expiry (0 if already expired)."""
        if not self._running:
            return self._timeout
        elapsed = time.monotonic() - self._last_feed
        remaining = self._timeout - elapsed
        return max(0.0, remaining)

    def __repr__(self) -> str:
        status = "expired" if self.is_expired else f"{self.time_remaining:.1f}s remaining"
        return f"Watchdog(timeout={self._timeout}s, {status})"
