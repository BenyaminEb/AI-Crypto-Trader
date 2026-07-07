"""Heartbeat monitor — periodic liveness signal for the trading node.

Regular heartbeats indicate the node is processing normally.
Missing heartbeats trigger health checks and recovery.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("crypto_trader.node.heartbeat")


class HeartbeatMonitor:
    """Periodic heartbeat emitter.

    Records a timestamp at regular intervals. External monitors
    (supervisor, health checks) use last_beat and is_alive to
    determine if the node is responsive.
    """

    def __init__(self, interval_seconds: float = 5.0) -> None:
        self._interval = interval_seconds
        self._last_beat: datetime | None = None
        self._timeout_multiplier = 3  # Allow 3 missed beats
        self._task: asyncio.Task[Any] | None = None
        self._running = False

    @property
    def last_beat(self) -> datetime | None:
        return self._last_beat

    @property
    def is_alive(self) -> bool:
        """True if heartbeat received within timeout window."""
        if self._last_beat is None:
            return False
        elapsed = (datetime.now(timezone.utc) - self._last_beat).total_seconds()
        return elapsed < (self._interval * self._timeout_multiplier)

    @property
    def interval(self) -> float:
        return self._interval

    @property
    def milliseconds_since_last_beat(self) -> float:
        """Ms since last heartbeat. Returns -1 if never beat."""
        if self._last_beat is None:
            return -1.0
        return (
            datetime.now(timezone.utc) - self._last_beat
        ).total_seconds() * 1000

    async def start(self) -> None:
        """Start emitting heartbeats at regular intervals."""
        if self._running:
            logger.warning("Heartbeat already running")
            return
        self._running = True
        self._task = asyncio.create_task(self._beat_loop())
        logger.info(
            "Heartbeat started (interval=%.1fs)", self._interval
        )

    async def stop(self) -> None:
        """Stop the heartbeat loop."""
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Heartbeat stopped")

    async def _beat_loop(self) -> None:
        """Internal loop: record timestamp, sleep, repeat."""
        try:
            while self._running:
                self._last_beat = datetime.now(timezone.utc)
                logger.debug("Heartbeat: %s", self._last_beat.isoformat())
                await asyncio.sleep(self._interval)
        except asyncio.CancelledError:
            pass
