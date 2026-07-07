"""Tests for monitoring base DTOs."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from crypto_trader.application.monitoring.base import (
    Alert,
    HealthStatus,
    PerformanceSnapshot,
)


class TestHealthStatus:
    def test_frozen_dataclass(self) -> None:
        ts = datetime.now(timezone.utc)
        hs = HealthStatus(
            component="market_data",
            healthy=True,
            last_check=ts,
            details="All good",
            error=None,
        )
        assert hs.component == "market_data"
        assert hs.healthy
        assert hs.details == "All good"
        assert hs.error is None

    def test_immutability(self) -> None:
        ts = datetime.now(timezone.utc)
        hs = HealthStatus(component="a", healthy=True, last_check=ts)
        with pytest.raises(AttributeError):
            hs.healthy = False  # type: ignore[misc]

    def test_defaults(self) -> None:
        ts = datetime.now(timezone.utc)
        hs = HealthStatus(component="a", healthy=False, last_check=ts)
        assert hs.details == ""
        assert hs.error is None


class TestAlert:
    def test_frozen_dataclass(self) -> None:
        alert = Alert(
            alert_id="alert-1",
            severity="critical",
            component="execution_engine",
            message="Order failed",
        )
        assert alert.alert_id == "alert-1"
        assert alert.severity == "critical"
        assert alert.component == "execution_engine"
        assert not alert.resolved

    def test_default_timestamp(self) -> None:
        alert = Alert(
            alert_id="a1",
            severity="warning",
            component="router",
            message="High latency",
        )
        assert isinstance(alert.timestamp, datetime)

    def test_resolved_true(self) -> None:
        alert = Alert(
            alert_id="a1",
            severity="info",
            component="test",
            message="done",
            resolved=True,
        )
        assert alert.resolved


class TestPerformanceSnapshot:
    def test_frozen_dataclass(self) -> None:
        ts = datetime.now(timezone.utc)
        snap = PerformanceSnapshot(
            timestamp=ts,
            cpu_percent=45.0,
            memory_mb=1024.0,
            latency_ms=12.5,
            throughput=100.0,
            queue_size=5,
        )
        assert snap.cpu_percent == 45.0
        assert snap.memory_mb == 1024.0
        assert snap.latency_ms == 12.5

    def test_defaults(self) -> None:
        ts = datetime.now(timezone.utc)
        snap = PerformanceSnapshot(timestamp=ts)
        assert snap.cpu_percent == 0.0
        assert snap.memory_mb == 0.0
        assert snap.latency_ms == 0.0
        assert snap.throughput == 0.0
        assert snap.queue_size == 0
