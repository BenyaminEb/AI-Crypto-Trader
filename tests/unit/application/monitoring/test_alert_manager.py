"""Tests for AlertManager."""
from __future__ import annotations

from crypto_trader.application.monitoring.alert_manager import AlertManager
from crypto_trader.application.monitoring.base import Alert


class TestAlertManager:
    def test_raise_alert_creates_alert(self) -> None:
        am = AlertManager()
        alert = am.raise_alert("critical", "engine", "Engine failure")
        assert isinstance(alert, Alert)
        assert alert.severity == "critical"
        assert alert.component == "engine"
        assert not alert.resolved

    def test_resolve_alert_marks_resolved(self) -> None:
        am = AlertManager()
        alert = am.raise_alert("warning", "router", "High latency")
        assert am.resolve_alert(alert.alert_id)
        # Check it's no longer active
        active = am.get_active_alerts()
        assert alert.alert_id not in [a.alert_id for a in active]

    def test_resolve_alert_nonexistent_returns_false(self) -> None:
        am = AlertManager()
        assert not am.resolve_alert("nonexistent")

    def test_get_active_alerts_filters_resolved(self) -> None:
        am = AlertManager()
        a1 = am.raise_alert("info", "comp-a", "msg1")
        a2 = am.raise_alert("warning", "comp-b", "msg2")
        am.resolve_alert(a1.alert_id)
        active = am.get_active_alerts()
        assert len(active) == 1
        assert active[0].alert_id == a2.alert_id

    def test_get_alerts_with_limit(self) -> None:
        am = AlertManager()
        for i in range(10):
            am.raise_alert("info", "comp", f"msg{i}")
        alerts = am.get_alerts(limit=5)
        assert len(alerts) == 5

    def test_get_alerts_default_limit(self) -> None:
        am = AlertManager()
        for i in range(200):
            am.raise_alert("info", "comp", f"msg{i}")
        alerts = am.get_alerts()
        assert len(alerts) == 100

    def test_get_alerts_by_component(self) -> None:
        am = AlertManager()
        am.raise_alert("info", "engine", "e1")
        am.raise_alert("info", "router", "r1")
        am.raise_alert("info", "engine", "e2")
        engine_alerts = am.get_alerts_by_component("engine")
        assert len(engine_alerts) == 2
        router_alerts = am.get_alerts_by_component("router")
        assert len(router_alerts) == 1
