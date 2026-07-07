"""System dashboard backend — aggregates monitoring data for UI.

Combines health, metrics, alerts, and resource monitors into
summary views for a real-time dashboard.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from crypto_trader.application.monitoring.alert_manager import AlertManager
from crypto_trader.application.monitoring.health_collector import (
    HealthCollector,
)
from crypto_trader.application.monitoring.metrics_collector import (
    MetricsCollector,
)
from crypto_trader.application.monitoring.monitors import (
    CPUMonitor,
    EventMonitor,
    LatencyMonitor,
    MemoryMonitor,
    QueueMonitor,
)


class SystemDashboardBackend:
    """Aggregates monitoring data for a real-time system dashboard.

    Args:
        health: Health collector instance.
        metrics: Metrics collector instance.
        alerts: Alert manager instance.
        monitors: Dict of named monitor instances.
    """

    def __init__(
        self,
        health: HealthCollector,
        metrics: MetricsCollector,
        alerts: AlertManager,
        monitors: dict[str, Any] | None = None,
    ) -> None:
        self._health = health
        self._metrics = metrics
        self._alerts = alerts
        self._monitors = monitors or {}

    async def get_system_status(self) -> dict[str, Any]:
        """Overall system status combining health, alerts, and monitors."""
        health_statuses = self._health.all_statuses()
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "healthy": self._health.is_system_healthy(),
            "components": [
                {
                    "name": s.component,
                    "healthy": s.healthy,
                    "last_check": s.last_check.isoformat(),
                    "details": s.details,
                    "error": s.error,
                }
                for s in health_statuses
            ],
            "active_alerts": len(self._alerts.get_active_alerts()),
        }

    async def get_performance_summary(self) -> dict[str, Any]:
        """Performance metrics summary from all monitors."""
        summary: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        cpu = self._monitors.get("cpu")
        if cpu:
            summary["cpu"] = {"avg": cpu.avg()}

        mem = self._monitors.get("memory")
        if mem:
            summary["memory"] = {"peak": mem.peak()}

        return summary

    async def get_alerts_summary(self) -> dict[str, Any]:
        """Summary of recent alerts."""
        active = self._alerts.get_active_alerts()
        recent = self._alerts.get_alerts(limit=50)
        return {
            "total_active": len(active),
            "active": [
                {
                    "id": a.alert_id,
                    "severity": a.severity,
                    "component": a.component,
                    "message": a.message,
                    "timestamp": a.timestamp.isoformat(),
                }
                for a in active
            ],
            "recent_total": len(recent),
        }

    async def get_health_summary(self) -> dict[str, Any]:
        """Health summary for all components."""
        statuses = self._health.all_statuses()
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "system_healthy": self._health.is_system_healthy(),
            "components": [
                {
                    "name": s.component,
                    "healthy": s.healthy,
                    "last_check": s.last_check.isoformat(),
                    "details": s.details,
                    "error": s.error,
                }
                for s in statuses
            ],
        }
