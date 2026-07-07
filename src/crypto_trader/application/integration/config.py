"""Runtime configuration — immutable settings for the trading runtime.

Defines all configurable parameters in one place.
No business logic — pure data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class RuntimeConfig:
    """Immutable runtime configuration.

    All defaults target PAPER mode.
    """

    # ── General ──────────────────────────────────────────────────
    node_id: str = "trading-node-1"
    environment: str = "paper"  # paper | sandbox | live

    # ── Market data ──────────────────────────────────────────────
    exchanges: tuple[str, ...] = ("toobit",)
    symbols: tuple[str, ...] = ("BTC/USDT", "ETH/USDT")
    timeframes: tuple[str, ...] = ("1m", "5m", "1h")

    # ── Collector ────────────────────────────────────────────────
    collect_interval_seconds: float = 60.0

    # ── Indicators ───────────────────────────────────────────────
    indicators: tuple[str, ...] = ("ema_cross", "rsi", "macd")

    # ── Strategy ─────────────────────────────────────────────────
    strategies: tuple[str, ...] = ("ema_cross",)

    # ── Risk ─────────────────────────────────────────────────────
    max_position_size_pct: Decimal = Decimal("5.0")
    max_drawdown_pct: Decimal = Decimal("20.0")
    min_confidence: str = "MEDIUM"

    # ── Execution ────────────────────────────────────────────────
    initial_capital: Decimal = Decimal("100000")

    # ── Scheduler ────────────────────────────────────────────────
    tick_interval_seconds: float = 60.0

    # ── Monitoring ───────────────────────────────────────────────
    metrics_enabled: bool = True
    health_check_interval: float = 30.0

    # ── Persistence ──────────────────────────────────────────────
    persist_enabled: bool = True
    flush_interval_seconds: float = 5.0

    # ── Extra ────────────────────────────────────────────────────
    extra: dict[str, Any] = field(default_factory=dict)
