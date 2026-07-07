"""Health check endpoint for the dashboard itself."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class DashboardHealth:
    """Track dashboard's own health — uptime, connected clients, errors."""

    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    websocket_clients: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def uptime_seconds(self) -> float:
        return (datetime.now(timezone.utc) - self.started_at).total_seconds()

    def snapshot(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "uptime_seconds": self.uptime_seconds,
            "websocket_clients": self.websocket_clients,
            "errors": list(self.errors[-10:]),
            "error_count": len(self.errors),
        }
