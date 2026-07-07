"""Tests for HealthMonitor."""
from __future__ import annotations

from crypto_trader.application.node.health_monitor import HealthMonitor


class TestHealthMonitor:
    def test_set_healthy(self) -> None:
        h = HealthMonitor()
        h.set_healthy("market_data")
        assert h.is_healthy("market_data")

    def test_set_unhealthy(self) -> None:
        h = HealthMonitor()
        h.set_unhealthy("market_data", "Connection lost")
        assert not h.is_healthy("market_data")

    def test_is_healthy_unknown_component(self) -> None:
        h = HealthMonitor()
        assert not h.is_healthy("nonexistent")

    def test_all_healthy_true(self) -> None:
        h = HealthMonitor()
        h.set_healthy("a")
        h.set_healthy("b")
        assert h.all_healthy()

    def test_all_healthy_false_when_one_unhealthy(self) -> None:
        h = HealthMonitor()
        h.set_healthy("a")
        h.set_unhealthy("b", "err")
        assert not h.all_healthy()

    def test_all_healthy_false_when_empty(self) -> None:
        h = HealthMonitor()
        assert not h.all_healthy()

    def test_unhealthy_components(self) -> None:
        h = HealthMonitor()
        h.set_healthy("a")
        h.set_unhealthy("b", "err1")
        h.set_unhealthy("c", "err2")
        unhealthy = h.get_unhealthy()
        assert "b" in unhealthy
        assert "c" in unhealthy
        assert "a" not in unhealthy

    def test_check_component_returns_status(self) -> None:
        h = HealthMonitor()
        h.set_healthy("router")
        status = h.check_component("router")
        assert status["status"] == "healthy"

    def test_check_component_unknown(self) -> None:
        h = HealthMonitor()
        status = h.check_component("unknown")
        assert status["status"] == "unknown"

    def test_check_all_returns_all(self) -> None:
        h = HealthMonitor()
        h.set_healthy("a")
        h.set_unhealthy("b", "err")
        checks = h.check_all()
        assert len(checks) == 2
        assert "a" in checks
        assert "b" in checks
