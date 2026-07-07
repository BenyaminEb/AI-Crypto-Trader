"""ReplayScheduler — manages replay session lifecycle."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import Any, AsyncGenerator

from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.replay.base import ReplayConfig, ReplaySession, ReplayTick
from crypto_trader.application.replay.clock import ReplayClock


class ReplayScheduler:
    """Schedules and manages replay sessions.

    Supports multiple concurrent sessions, pause/resume/stop,
    speed control, and step-through mode.
    """

    def __init__(self, market_data: MarketDataService) -> None:
        self._market_data = market_data
        self._sessions: dict[str, _SessionState] = {}

    async def create_session(self, config: ReplayConfig) -> ReplaySession:
        """Create a new replay session from config."""
        session_id = uuid.uuid4().hex[:12]
        session = ReplaySession(
            session_id=session_id,
            config=config,
        )
        self._sessions[session_id] = _SessionState(
            session=session,
            clock=ReplayClock(config),
            candles=[],
        )
        return session

    async def start_session(
        self,
        session_id: str,
    ) -> AsyncGenerator[ReplayTick, None]:
        """Start or resume streaming ticks for a session."""
        state = self._get_state(session_id)
        if state.session.status == "completed":
            return

        state.session = _update_status(state.session, "running")
        config = state.session.config

        # Fetch candles if not already loaded
        if not state.candles:
            state.candles = await self._fetch_candles(config)

        total = len(state.candles)
        state.session = _update_total(state.session, total)
        start_idx = state.session.current_index

        for idx in range(start_idx, total):
            state.session = _update_index(state.session, idx)

            if state.stopped:
                state.session = _update_status(state.session, "stopped")
                return

            while state.session.status == "paused":
                await asyncio.sleep(0.1)
                if state.stopped:
                    state.session = _update_status(state.session, "stopped")
                    return

            candle = state.candles[idx]
            tick = self._build_tick(candle, idx, config)

            if idx > 0:
                prev_time = state.candles[idx - 1].open_time
                curr_time = candle.open_time
                interval = (curr_time - prev_time).total_seconds()
            else:
                interval = _timeframe_seconds(config.timeframe)

            await state.clock.tick(interval)
            yield tick

        state.session = _update_status(state.session, "completed")

    async def pause_session(self, session_id: str) -> None:
        state = self._get_state(session_id)
        if state.session.status != "running":
            return
        state.session = _update_status(state.session, "paused")
        state.clock.pause()

    async def resume_session(self, session_id: str) -> None:
        state = self._get_state(session_id)
        if state.session.status != "paused":
            return
        state.session = _update_status(state.session, "running")
        state.clock.resume()

    async def stop_session(self, session_id: str) -> None:
        state = self._get_state(session_id)
        state.stopped = True

    async def set_speed(self, session_id: str, speed: int) -> None:
        state = self._get_state(session_id)
        state.clock.set_speed(speed)

    async def step(self, session_id: str) -> None:
        state = self._get_state(session_id)
        state.clock.step()

    def get_session(self, session_id: str) -> ReplaySession | None:
        state = self._sessions.get(session_id)
        return state.session if state is not None else None

    def list_sessions(self) -> list[ReplaySession]:
        return [s.session for s in self._sessions.values()]

    async def _fetch_candles(self, config: ReplayConfig) -> list[Any]:
        """Fetch OHLCV candles from market data service."""
        all_candles: list[Any] = []
        for symbol in config.symbols:
            candles = await self._market_data.get_ohlcv(
                config.exchange, symbol, config.timeframe, limit=50000,
            )
            # Filter by date range
            filtered = [
                c for c in candles
                if config.start_date <= c.open_time <= config.end_date
            ]
            all_candles.extend(filtered)
        # Sort by time
        all_candles.sort(key=lambda c: c.open_time)
        return all_candles

    def _build_tick(self, candle: Any, index: int, config: ReplayConfig) -> ReplayTick:
        """Build a ReplayTick from an OHLCV candle."""
        return ReplayTick(
            timestamp=candle.open_time,
            symbol=candle.symbol.value if hasattr(candle.symbol, 'value') else str(candle.symbol),
            ohlcv=candle,
            tick_index=index,
        )

    def _get_state(self, session_id: str) -> _SessionState:
        if session_id not in self._sessions:
            raise KeyError(f"Session not found: {session_id}")
        return self._sessions[session_id]


class _SessionState:
    """Internal mutable state for a replay session."""

    __slots__ = ("session", "clock", "candles", "stopped")

    def __init__(
        self,
        session: ReplaySession,
        clock: ReplayClock,
        candles: list[Any],
    ) -> None:
        self.session = session
        self.clock = clock
        self.candles = candles
        self.stopped = False


def _update_status(session: ReplaySession, status: str) -> ReplaySession:
    return ReplaySession(
        session_id=session.session_id,
        config=session.config,
        started_at=session.started_at,
        current_index=session.current_index,
        total_ticks=session.total_ticks,
        status=status,
    )


def _update_index(session: ReplaySession, idx: int) -> ReplaySession:
    return ReplaySession(
        session_id=session.session_id,
        config=session.config,
        started_at=session.started_at,
        current_index=idx,
        total_ticks=session.total_ticks,
        status=session.status,
    )


def _update_total(session: ReplaySession, total: int) -> ReplaySession:
    return ReplaySession(
        session_id=session.session_id,
        config=session.config,
        started_at=session.started_at,
        current_index=session.current_index,
        total_ticks=total,
        status=session.status,
    )


def _timeframe_seconds(timeframe: str) -> float:
    unit = timeframe[-1]
    value = int(timeframe[:-1])
    if unit == "m":
        return value * 60.0
    elif unit == "h":
        return value * 3600.0
    elif unit == "d":
        return value * 86400.0
    elif unit == "w":
        return value * 604800.0
    return 60.0
