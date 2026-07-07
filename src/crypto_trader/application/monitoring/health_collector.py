"""Health collector — aggregate health statuses for all components."""
from __future__ import annotations

from datetime import datetime, timezone

from crypto_trader.application.monitoring.base import HealthStatus


class HealthCollector:
    """Tracks health status for all system components."""

    def __init__(self) -> None:
        self._statuses: dict[str, HealthStatus] = {}

    def report_healthy(self, component: str, details: str = "") -> None:
        """Mark a component as healthy."""
        self._statuses[component] = HealthStatus(
            component=component,
            healthy=True,
            last_check=datetime.now(timezone.utc),
            details=details,
        )

    def report_unhealthy(self, component: str, error: str) -> None:
        """Mark a component as unhealthy."""
        self._statuses[component] = HealthStatus(
            component=component,
            healthy=False,
            last_check=datetime.now(timezone.utc),
            error=error,
        )

    def get_status(self, component: str) -> HealthStatus | None:
        """Get health status for a specific component."""
        return self._statuses.get(component)

    def all_statuses(self) -> list[HealthStatus]:
        """Get health status for all tracked components."""
        return list(self._statuses.values())

    def is_system_healthy(self) -> bool:
        """Return True if all tracked components are healthy."""
        return all(s.healthy for s in self._statuses.values())
