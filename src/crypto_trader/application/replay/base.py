"""Immutable DTOs for replay engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class ReplayConfig:
    """Configuration for a replay session.

    Defines what data to replay and how fast.
    """

    exchange: str
    symbols: tuple[str, ...]
    timeframe: str
    start_date: datetime
    end_date: datetime
    speed: int = 1  # 1x, 2x, 5x, 10x, 100x
    step_mode: bool = False
    include_trades: bool = False
    include_orderbook: bool = False


@dataclass(frozen=True)
class ReplayTick:
    """Single tick emitted during replay.

    Carries one candle plus optional trades/orderbook at that moment.
    """

    timestamp: datetime
    symbol: str
    ohlcv: Any | None  # OHLCV candle
    trades: tuple[Any, ...] = ()
    orderbook: Any | None = None
    tick_index: int = 0


@dataclass(frozen=True)
class ReplaySession:
    """Tracks state of a single replay session."""

    session_id: str
    config: ReplayConfig
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    current_index: int = 0
    total_ticks: int = 0
    status: str = "created"  # created, running, paused, completed, error
