"""Core monitoring data types.

Frozen dataclasses for health status, alerts, and performance snapshots.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class HealthStatus:
    """Health check result for a single component."""

    component: str
    healthy: bool
    last_check: datetime
    details: str = ""
    error: str | None = None


@dataclass(frozen=True)
class Alert:
    """System alert — info, warning, or critical."""

    alert_id: str
    severity: str  # "info", "warning", "critical"
    component: str
    message: str
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    resolved: bool = False


@dataclass(frozen=True)
class PerformanceSnapshot:
    """Point-in-time snapshot of system performance."""

    timestamp: datetime
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    latency_ms: float = 0.0
    throughput: float = 0.0
    queue_size: int = 0
