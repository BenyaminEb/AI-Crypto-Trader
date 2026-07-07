"""Health monitor — tracks component health across the trading node.

Each component (market data, indicators, strategy engine, risk engine,
execution engine, portfolio) registers its health status.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class HealthMonitor:
    """Monitors health of all trading node components."""

    def __init__(self) -> None:
        self._components: dict[str, dict[str, Any]] = {}

    def check_all(self) -> dict[str, dict[str, Any]]:
        """Health status for all components."""
        return dict(self._components)

    def check_component(self, name: str) -> dict[str, Any]:
        """Health for a single component."""
        result = self._components.get(name)
        if result is None:
            return {
                "status": "unknown",
                "details": "Component not registered",
                "last_check": "",
                "error": "",
            }
        return dict(result)

    def set_healthy(
        self, component: str, details: str = ""
    ) -> None:
        """Mark a component as healthy."""
        self._components[component] = {
            "status": "healthy",
            "details": details,
            "last_check": datetime.now(timezone.utc).isoformat(),
            "error": "",
        }

    def set_unhealthy(
        self, component: str, error: str
    ) -> None:
        """Mark a component as unhealthy."""
        self._components[component] = {
            "status": "unhealthy",
            "details": "",
            "last_check": datetime.now(timezone.utc).isoformat(),
            "error": error,
        }

    def is_healthy(self, component: str) -> bool:
        """Check if a specific component is healthy."""
        result = self._components.get(component)
        if result is None:
            return False
        return result.get("status") == "healthy"

    def all_healthy(self) -> bool:
        """True if all registered components are healthy."""
        if not self._components:
            return False
        return all(
            c.get("status") == "healthy"
            for c in self._components.values()
        )

    def get_unhealthy(self) -> list[str]:
        """List unhealthy component names."""
        return [
            name
            for name, c in self._components.items()
            if c.get("status") != "healthy"
        ]
