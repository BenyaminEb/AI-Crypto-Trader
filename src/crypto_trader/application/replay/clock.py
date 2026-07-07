"""ReplayClock — controls replay timing with speed multiplier."""

from __future__ import annotations

import asyncio
from crypto_trader.application.replay.base import ReplayConfig


class ReplayClock:
    """Controls replay timing based on speed multiplier.

    1x = real time between candles (60s for 1m), 2x = half, etc.
    Step mode returns immediately from tick(), advances one tick per step() call.
    """

    def __init__(self, config: ReplayConfig) -> None:
        self._speed = config.speed
        self._step_mode = config.step_mode
        self._paused = False
        self._step_ready: asyncio.Event | None = None

    async def tick(self, actual_interval: float) -> None:
        """Wait appropriate time based on speed multiplier.

        actual_interval is wall-clock seconds between candles
        (e.g. 60 for 1m, 300 for 5m). At 1x speed wait full
        interval. At 2x wait half, etc. Step mode returns
        immediately without waiting.
        """
        if self._step_mode:
            self._step_ready = asyncio.Event()
            await self._step_ready.wait()
            self._step_ready = None
            return

        if self._paused:
            await self._wait_while_paused()

        wait_time = actual_interval / self._speed
        await asyncio.sleep(wait_time)

    def pause(self) -> None:
        """Pause clock. tick() will block until resume()."""
        self._paused = True

    def resume(self) -> None:
        """Resume clock after pause."""
        self._paused = False

    def set_speed(self, speed: int) -> None:
        """Change replay speed multiplier."""
        if speed < 1:
            speed = 1
        self._speed = speed

    def step(self) -> None:
        """Advance one tick in step mode."""
        if self._step_ready is not None:
            self._step_ready.set()

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def is_step_mode(self) -> bool:
        return self._step_mode

    async def _wait_while_paused(self) -> None:
        """Block while paused, checking periodically."""
        while self._paused:
            await asyncio.sleep(0.1)
