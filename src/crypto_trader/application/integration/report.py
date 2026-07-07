"""RuntimeReport — system-wide report after a run.

Aggregates counters, timings, and health from all subsystems.
No business logic — pure aggregation.
"""
from __future__ import annotations

from decimal import Decimal
from datetime import datetime, timezone
from typing import Any


class RuntimeReport:
    """Generates a post-run report from runtime context + subsystems."""

    def __init__(self) -> None:
        self._start_time: datetime | None = None
        self._end_time: datetime | None = None

    def start(self) -> None:
        self._start_time = datetime.now(timezone.utc)

    def finish(self) -> None:
        self._end_time = datetime.now(timezone.utc)

    def generate(self, ctx: Any) -> dict[str, Any]:
        """Build report dict from runtime context."""
        duration = 0.0
        if self._start_time and self._end_time:
            duration = (self._end_time - self._start_time).total_seconds()

        return {
            "startup_duration_seconds": duration,
            "runtime_seconds": ctx.uptime_seconds,
            "total_ticks": ctx.total_ticks,
            "events_processed": ctx.total_events_processed,
            "signals_generated": ctx.total_signals_generated,
            "trades_executed": ctx.total_trades_executed,
            "trades_rejected": ctx.total_trades_rejected,
            "avg_latency_ms": ctx.avg_pipeline_latency_ms,
            "peak_latency_ms": ctx.peak_pipeline_latency_ms,
            "errors": ctx.total_errors,
        }
