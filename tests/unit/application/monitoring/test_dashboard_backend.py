"""Tests for SystemDashboardBackend."""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.monitoring.alert_manager import AlertManager
from crypto_trader.application.monitoring.dashboard_backend import (
    SystemDashboardBackend,
)
from crypto_trader.application.monitoring.health_collector import (
    HealthCollector,
)
from crypto_trader.application.monitoring.metrics_collector import (
    MetricsCollector,
)
from crypto_trader.application.monitoring.monitors import (
    CPUMonitor,
    MemoryMonitor,
)


@pytest_asyncio.fixture
async def dashboard() -> SystemDashboardBackend:
    health = HealthCollector()
    health.report_healthy("engine")
    health.report_healthy("router")

    metrics = MetricsCollector()

    alerts = AlertManager()
    alerts.raise_alert("warning", "engine", "High latency")

    monitors = {
        "cpu": CPUMonitor(),
        "memory": MemoryMonitor(),
    }

    return SystemDashboardBackend(
        health=health,
        metrics=metrics,
        alerts=alerts,
        monitors=monitors,
    )


class TestSystemDashboardBackend:
    @pytest.mark.asyncio
    async def test_get_system_status(self, dashboard: SystemDashboardBackend) -> None:
        status = await dashboard.get_system_status()
        assert "timestamp" in status
        assert "healthy" in status
        assert "components" in status
        assert "active_alerts" in status
        assert status["active_alerts"] == 1

    @pytest.mark.asyncio
    async def test_get_performance_summary(
        self, dashboard: SystemDashboardBackend
    ) -> None:
        summary = await dashboard.get_performance_summary()
        assert "timestamp" in summary
        assert "cpu" in summary
        assert "memory" in summary

    @pytest.mark.asyncio
    async def test_get_alerts_summary(
        self, dashboard: SystemDashboardBackend
    ) -> None:
        summary = await dashboard.get_alerts_summary()
        assert "total_active" in summary
        assert "active" in summary
        assert "recent_total" in summary
        assert summary["total_active"] == 1

    @pytest.mark.asyncio
    async def test_get_health_summary(
        self, dashboard: SystemDashboardBackend
    ) -> None:
        summary = await dashboard.get_health_summary()
        assert "timestamp" in summary
        assert "system_healthy" in summary
        assert "components" in summary
        assert summary["system_healthy"]
        assert len(summary["components"]) == 2

    @pytest.mark.asyncio
    async def test_empty_monitors(self) -> None:
        dashboard = SystemDashboardBackend(
            health=HealthCollector(),
            metrics=MetricsCollector(),
            alerts=AlertManager(),
        )
        summary = await dashboard.get_performance_summary()
        assert "cpu" not in summary
        assert "memory" not in summary
