"""Alert manager — raises, resolves, and queries system alerts."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from ulid import ULID

from crypto_trader.application.monitoring.base import Alert


class AlertManager:
    """Manages system alerts with severity levels.

    Severity: "info", "warning", "critical".
    """

    def __init__(self) -> None:
        self._alerts: list[Alert] = []

    def raise_alert(
        self, severity: str, component: str, message: str
    ) -> Alert:
        """Raise a new alert."""
        alert = Alert(
            alert_id=str(ULID()),
            severity=severity,
            component=component,
            message=message,
            timestamp=datetime.now(timezone.utc),
        )
        self._alerts.append(alert)
        return alert

    def resolve_alert(self, alert_id: str) -> bool:
        """Mark an alert as resolved. Returns True if found."""
        for i, alert in enumerate(self._alerts):
            if alert.alert_id == alert_id:
                self._alerts[i] = Alert(
                    alert_id=alert.alert_id,
                    severity=alert.severity,
                    component=alert.component,
                    message=alert.message,
                    timestamp=alert.timestamp,
                    resolved=True,
                )
                return True
        return False

    def get_active_alerts(self) -> list[Alert]:
        """Get all unresolved alerts."""
        return [a for a in self._alerts if not a.resolved]

    def get_alerts(self, limit: int = 100) -> list[Alert]:
        """Get recent alerts up to limit."""
        return list(self._alerts[-limit:])

    def get_alerts_by_component(self, component: str) -> list[Alert]:
        """Get all alerts for a specific component."""
        return [a for a in self._alerts if a.component == component]
