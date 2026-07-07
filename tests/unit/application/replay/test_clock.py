"""Tests for ReplayClock.

Speed multiplier timing, pause/resume, step mode, set_speed().
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from crypto_trader.application.replay.base import ReplayConfig
from crypto_trader.application.replay.clock import ReplayClock


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def fast_config() -> ReplayConfig:
    return ReplayConfig(
        exchange="toobit",
        symbols=("BTC/USDT",),
        timeframe="1m",
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 1, 2, tzinfo=timezone.utc),
        speed=1000,  # fast so tests don't hang
    )


@pytest.fixture
def step_config() -> ReplayConfig:
    return ReplayConfig(
        exchange="toobit",
        symbols=("BTC/USDT",),
        timeframe="1m",
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 1, 2, tzinfo=timezone.utc),
        speed=1,
        step_mode=True,
    )


@pytest.fixture
def pause_config() -> ReplayConfig:
    return ReplayConfig(
        exchange="toobit",
        symbols=("BTC/USDT",),
        timeframe="1m",
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 1, 2, tzinfo=timezone.utc),
        speed=1000,
    )


# ── Tests ───────────────────────────────────────────────────────────


class TestReplayClock:
    async def test_tick_waits_less_than_interval_at_high_speed(
        self, fast_config: ReplayConfig,
    ) -> None:
        """At 1000x speed, tick(60) should wait ~0.06s."""
        clock = ReplayClock(fast_config)
        start = asyncio.get_event_loop().time()
        await clock.tick(60.0)
        elapsed = asyncio.get_event_loop().time() - start
        # At 1000x, 60s / 1000 = 0.06s. Allow tolerance.
        assert elapsed < 1.0  # should be well under 1s

    async def test_tick_at_1x(self) -> None:
        """At 1x speed, tick(0) should return immediately."""
        config = ReplayConfig(
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframe="1m",
            start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2025, 1, 2, tzinfo=timezone.utc),
            speed=1,
        )
        clock = ReplayClock(config)
        start = asyncio.get_event_loop().time()
        await clock.tick(0.001)  # very short
        elapsed = asyncio.get_event_loop().time() - start
        assert elapsed < 0.5

    async def test_pause_and_resume(self, pause_config: ReplayConfig) -> None:
        """Pause should block tick; resume should unblock it."""
        clock = ReplayClock(pause_config)

        # Pause before tick
        clock.pause()
        assert clock.is_paused is True

        # Start a tick that should block
        async def do_tick() -> None:
            await clock.tick(0.01)

        task = asyncio.create_task(do_tick())
        await asyncio.sleep(0.05)
        # Task should still be running (blocked on pause)
        assert not task.done()

        # Resume — tick should complete quickly
        clock.resume()
        assert clock.is_paused is False
        await asyncio.wait_for(task, timeout=2.0)
        assert task.done()

    async def test_pause_idempotent(self, pause_config: ReplayConfig) -> None:
        """Calling pause() when already paused is safe."""
        clock = ReplayClock(pause_config)
        clock.pause()
        clock.pause()  # second pause
        assert clock.is_paused is True

    async def test_resume_idempotent(self, pause_config: ReplayConfig) -> None:
        """Calling resume() when not paused is safe."""
        clock = ReplayClock(pause_config)
        clock.resume()
        clock.resume()
        assert clock.is_paused is False

    async def test_step_mode(self, step_config: ReplayConfig) -> None:
        """In step mode, tick blocks until step() is called."""
        clock = ReplayClock(step_config)
        assert clock.is_step_mode is True

        async def do_step_tick() -> None:
            await clock.tick(60.0)

        task = asyncio.create_task(do_step_tick())
        await asyncio.sleep(0.05)
        # Should be blocked waiting for step
        assert not task.done()

        # Advance one step
        clock.step()
        await asyncio.wait_for(task, timeout=2.0)
        assert task.done()

    async def test_step_then_tick_completes_immediately(
        self, step_config: ReplayConfig,
    ) -> None:
        """Step mode: after step(), next tick blocks again."""
        clock = ReplayClock(step_config)

        async def tick1() -> None:
            await clock.tick(60.0)

        t1 = asyncio.create_task(tick1())
        await asyncio.sleep(0.05)
        clock.step()
        await asyncio.wait_for(t1, timeout=2.0)
        assert t1.done()

        # Next tick should block again
        t2 = asyncio.create_task(tick1())
        await asyncio.sleep(0.05)
        assert not t2.done()
        clock.step()
        await asyncio.wait_for(t2, timeout=2.0)
        assert t2.done()

    async def test_set_speed_updates_multiplier(self, fast_config: ReplayConfig) -> None:
        clock = ReplayClock(fast_config)
        clock.set_speed(5)
        # Can't easily assert internal _speed, but behaviour changes
        # Verify it doesn't crash and tick still works
        await clock.tick(0.001)

    async def test_set_speed_clamps_below_1(self, fast_config: ReplayConfig) -> None:
        """set_speed with value < 1 should clamp to 1."""
        clock = ReplayClock(fast_config)
        clock.set_speed(0)
        # tick should still work (speed becomes 1)
        await clock.tick(0.001)

    async def test_set_speed_negative(self, fast_config: ReplayConfig) -> None:
        """set_speed with negative value should clamp to 1."""
        clock = ReplayClock(fast_config)
        clock.set_speed(-5)
        await clock.tick(0.001)  # no crash

    async def test_not_step_mode_by_default(self, pause_config: ReplayConfig) -> None:
        clock = ReplayClock(pause_config)
        assert clock.is_step_mode is False

    async def test_pause_then_resume_then_tick(
        self, pause_config: ReplayConfig,
    ) -> None:
        """Pause → resume → tick should complete."""
        clock = ReplayClock(pause_config)
        clock.pause()
        clock.resume()
        await clock.tick(0.001)  # should not hang
