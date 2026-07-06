"""Collector health tracking.

Maintains per-collector health metrics that can be queried
by monitoring or exposed via a health endpoint.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class CollectorStatus(Enum):
    """Operational status of a collector."""

    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    ERROR = "ERROR"
    STARTING = "STARTING"


@dataclass
class CollectorHealth:
    """Live health metrics for a single collector task.

    Each collector (ticker, orderbook, etc.) maintains its own
    health instance. The ``CollectorManager`` aggregates these
    for the overall system health.
    """

    data_type: str
    exchange: str
    symbol: str

    # ── State ───────────────────────────────────────────────────
    status: CollectorStatus = CollectorStatus.STOPPED
    last_error: str = ""
    last_error_time: datetime | None = None

    # ── Counters ─────────────────────────────────────────────────
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0

    # ── Timing ───────────────────────────────────────────────────
    last_success_time: datetime | None = None
    last_failure_time: datetime | None = None
    total_poll_time: float = 0.0
    poll_count: int = 0

    # ── Polling ──────────────────────────────────────────────────
    interval: float = 1.0
    is_polling: bool = False

    # ── Methods ──────────────────────────────────────────────────

    @property
    def avg_latency(self) -> float:
        """Average poll latency in seconds."""
        if self.poll_count == 0:
            return 0.0
        return self.total_poll_time / self.poll_count

    @property
    def uptime_ratio(self) -> float:
        """Ratio of successful polls to total attempts."""
        total = self.success_count + self.failure_count
        if total == 0:
            return 1.0
        return self.success_count / total

    def record_success(self, elapsed: float) -> None:
        """Record a successful poll cycle."""
        self.success_count += 1
        self.consecutive_failures = 0
        self.last_success_time = datetime.now(timezone.utc)
        self.total_poll_time += elapsed
        self.poll_count += 1
        self.status = CollectorStatus.RUNNING
        self.is_polling = False

    def record_failure(self, error: str, elapsed: float) -> None:
        """Record a failed poll cycle."""
        self.failure_count += 1
        self.consecutive_failures += 1
        self.last_failure_time = datetime.now(timezone.utc)
        self.last_error = error
        self.last_error_time = datetime.now(timezone.utc)
        self.total_poll_time += elapsed
        self.poll_count += 1
        self.status = CollectorStatus.ERROR
        self.is_polling = False

    def reset(self) -> None:
        """Reset all health counters (preserves identity)."""
        self.status = CollectorStatus.STOPPED
        self.last_error = ""
        self.last_error_time = None
        self.success_count = 0
        self.failure_count = 0
        self.consecutive_failures = 0
        self.last_success_time = None
        self.last_failure_time = None
        self.total_poll_time = 0.0
        self.poll_count = 0
        self.is_polling = False
