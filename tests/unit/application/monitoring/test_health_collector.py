"""Tests for HealthCollector."""
from __future__ import annotations

from crypto_trader.application.monitoring.base import HealthStatus
from crypto_trader.application.monitoring.health_collector import (
    HealthCollector,
)


class TestHealthCollector:
    def test_report_healthy(self) -> None:
        hc = HealthCollector()
        hc.report_healthy("market_data", "Connected")
        status = hc.get_status("market_data")
        assert status is not None
        assert status.healthy
        assert status.details == "Connected"

    def test_report_unhealthy(self) -> None:
        hc = HealthCollector()
        hc.report_unhealthy("market_data", "Connection lost")
        status = hc.get_status("market_data")
        assert status is not None
        assert not status.healthy
        assert status.error == "Connection lost"

    def test_get_status_unknown_returns_none(self) -> None:
        hc = HealthCollector()
        assert hc.get_status("nonexistent") is None

    def test_all_statuses(self) -> None:
        hc = HealthCollector()
        hc.report_healthy("a")
        hc.report_unhealthy("b", "err")
        statuses = hc.all_statuses()
        assert len(statuses) == 2
        assert all(isinstance(s, HealthStatus) for s in statuses)

    def test_all_statuses_empty(self) -> None:
        hc = HealthCollector()
        assert hc.all_statuses() == []

    def test_is_system_healthy_true(self) -> None:
        hc = HealthCollector()
        hc.report_healthy("a")
        hc.report_healthy("b")
        assert hc.is_system_healthy()

    def test_is_system_healthy_false_when_unhealthy(self) -> None:
        hc = HealthCollector()
        hc.report_healthy("a")
        hc.report_unhealthy("b", "err")
        assert not hc.is_system_healthy()

    def test_is_system_healthy_true_when_empty(self) -> None:
        hc = HealthCollector()
        assert hc.is_system_healthy()
