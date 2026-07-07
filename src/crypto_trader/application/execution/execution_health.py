"""Execution health checks — component-level health tracking.

Components register themselves and report healthy/unhealthy status.
Used by the monitoring system and node supervisor.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class ExecutionHealth:
    """Tracks health status of execution components."""

    def __init__(self) -> None:
        self._components: dict[str, dict[str, Any]] = {}

    def set_healthy(self, component: str, details: str = "") -> None:
        """Mark a component as healthy."""
        self._components[component] = {
            "status": "healthy",
            "details": details,
            "last_check": datetime.now(timezone.utc).isoformat(),
            "error": "",
        }

    def set_unhealthy(self, component: str, error: str) -> None:
        """Mark a component as unhealthy with error details."""
        self._components[component] = {
            "status": "unhealthy",
            "details": "",
            "last_check": datetime.now(timezone.utc).isoformat(),
            "error": error,
        }

    def check(self, component: str) -> dict[str, Any]:
        """Get health status for a component."""
        result = self._components.get(component)
        if result is None:
            return {
                "status": "unknown",
                "details": "Component not registered",
                "last_check": "",
                "error": "",
            }
        return dict(result)

    def all_checks(self) -> dict[str, dict[str, Any]]:
        """Get health status for all registered components."""
        return dict(self._components)

    def is_healthy(self, component: str) -> bool:
        """Check if a specific component is healthy."""
        result = self._components.get(component)
        if result is None:
            return False
        return result.get("status") == "healthy"

    def all_healthy(self) -> bool:
        """Check if all registered components are healthy."""
        if not self._components:
            return False
        return all(
            c.get("status") == "healthy"
            for c in self._components.values()
        )

    def unhealthy_components(self) -> list[str]:
        """List all components with unhealthy status."""
        return [
            name
            for name, c in self._components.items()
            if c.get("status") != "healthy"
        ]
