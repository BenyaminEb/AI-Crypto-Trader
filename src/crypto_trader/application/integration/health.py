"""RuntimeHealth — aggregates health from all subsystems.

Wraps health collectors from engine, node, and monitoring layers.
No health logic — only aggregation.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class RuntimeHealth:
    """Aggregate health from all runtime subsystems."""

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
        """Mark a component as unhealthy."""
        self._components[component] = {
            "status": "unhealthy",
            "details": "",
            "last_check": datetime.now(timezone.utc).isoformat(),
            "error": error,
        }

    def is_healthy(self) -> bool:
        """True if all registered components are healthy."""
        if not self._components:
            return False
        return all(
            c.get("status") == "healthy"
            for c in self._components.values()
        )

    def unhealthy_components(self) -> list[str]:
        """List components with unhealthy status."""
        return [
            name
            for name, c in self._components.items()
            if c.get("status") != "healthy"
        ]

    def snapshot(self) -> dict[str, Any]:
        """Full health snapshot."""
        return {
            "healthy": self.is_healthy(),
            "components": dict(self._components),
            "unhealthy_count": len(self.unhealthy_components()),
        }
