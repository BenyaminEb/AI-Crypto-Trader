"""RuntimeScheduler — periodic tick execution.

Runs the full pipeline at configured intervals.
Supports multiple symbols and exchanges.
No scheduling logic outside this file.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

logger = logging.getLogger("crypto_trader.integration.scheduler")


class RuntimeScheduler:
    """Periodic tick scheduler for the trading runtime.

    Calls the pipeline tick function every interval.
    Tracks tick count, errors, and timing.
    """

    def __init__(
        self,
        tick_fn: Callable[[], Any],
        interval_seconds: float = 60.0,
    ) -> None:
        self._tick_fn = tick_fn
        self._interval = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._tick_count = 0
        self._error_count = 0

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def tick_count(self) -> int:
        return self._tick_count

    @property
    def error_count(self) -> int:
        return self._error_count

    async def start(self) -> None:
        """Start the scheduler loop."""
        if self._running:
            logger.warning("Scheduler already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._loop())
        logger.info(
            "Scheduler started (interval=%.1fs)", self._interval
        )

    async def stop(self) -> None:
        """Stop the scheduler loop."""
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Scheduler stopped (ticks=%d, errors=%d)",
                     self._tick_count, self._error_count)

    async def _loop(self) -> None:
        """Main loop — calls tick_fn every interval."""
        while self._running:
            try:
                result = self._tick_fn()
                if asyncio.iscoroutine(result):
                    await result
                self._tick_count += 1
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._error_count += 1
                logger.error("Scheduler tick error: %s", e)

            await asyncio.sleep(self._interval)
