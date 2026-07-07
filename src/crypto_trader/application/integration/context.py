"""Runtime context — mutable state snapshot for the live runtime.

Carries counters, timestamps, and status across runtime ticks.
Not frozen — updated each cycle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any


@dataclass
class RuntimeContext:
    """Mutable runtime state — updated each tick cycle."""

    # ── Identity ─────────────────────────────────────────────────
    node_id: str = ""
    environment: str = ""

    # ── Timing ───────────────────────────────────────────────────
    started_at: datetime | None = None
    last_tick_at: datetime | None = None
    uptime_seconds: float = 0.0

    # ── Counters ─────────────────────────────────────────────────
    total_ticks: int = 0
    total_events_processed: int = 0
    total_signals_generated: int = 0
    total_trades_executed: int = 0
    total_trades_rejected: int = 0

    # ── Pipeline latency ─────────────────────────────────────────
    avg_pipeline_latency_ms: float = 0.0
    peak_pipeline_latency_ms: float = 0.0

    # ── Health ───────────────────────────────────────────────────
    errors: list[str] = field(default_factory=list)
    total_errors: int = 0

    # ── Extra ────────────────────────────────────────────────────
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to plain dict for reporting."""
        return {
            "node_id": self.node_id,
            "environment": self.environment,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "last_tick_at": self.last_tick_at.isoformat() if self.last_tick_at else None,
            "uptime_seconds": self.uptime_seconds,
            "total_ticks": self.total_ticks,
            "total_events_processed": self.total_events_processed,
            "total_signals_generated": self.total_signals_generated,
            "total_trades_executed": self.total_trades_executed,
            "total_trades_rejected": self.total_trades_rejected,
            "avg_pipeline_latency_ms": self.avg_pipeline_latency_ms,
            "peak_pipeline_latency_ms": self.peak_pipeline_latency_ms,
            "total_errors": self.total_errors,
        }
