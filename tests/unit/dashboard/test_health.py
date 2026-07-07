"""Tests for DashboardHealth."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from crypto_trader.dashboard.health import DashboardHealth


class TestDashboardHealthDefaults:
    """Verify default init values."""

    def test_started_at_is_set(self) -> None:
        health = DashboardHealth()
        assert health.started_at is not None
        # should be close to now (within 5 seconds)
        delta = abs((datetime.now(timezone.utc) - health.started_at).total_seconds())
        assert delta < 5

    def test_websocket_clients_default(self) -> None:
        health = DashboardHealth()
        assert health.websocket_clients == 0

    def test_errors_default(self) -> None:
        health = DashboardHealth()
        assert health.errors == []


class TestDashboardHealthUptime:
    """Verify uptime_seconds property."""

    def test_uptime_zero_for_fresh_instance(self) -> None:
        health = DashboardHealth()
        # started_at is set on init, so uptime should be >= 0
        assert health.uptime_seconds >= 0

    def test_uptime_increases_with_time(self) -> None:
        past = datetime.now(timezone.utc) - timedelta(seconds=10)
        health = DashboardHealth()
        health.started_at = past
        uptime = health.uptime_seconds
        assert uptime >= 10.0

    def test_uptime_exact_value(self) -> None:
        """Set started_at to exactly 5 seconds ago."""
        now = datetime.now(timezone.utc)
        health = DashboardHealth()
        health.started_at = now - timedelta(seconds=5, microseconds=0)
        uptime = health.uptime_seconds
        assert uptime >= 5.0
        assert uptime < 6.0


class TestDashboardHealthClientCounting:
    """Verify websocket_clients tracking."""

    def test_increment_clients(self) -> None:
        health = DashboardHealth()
        health.websocket_clients = 3
        assert health.websocket_clients == 3

    def test_multiple_clients(self) -> None:
        health = DashboardHealth()
        health.websocket_clients = 10
        assert health.websocket_clients == 10

    def test_clients_reset(self) -> None:
        health = DashboardHealth()
        health.websocket_clients = 5
        health.websocket_clients = 0
        assert health.websocket_clients == 0


class TestDashboardHealthErrorCollection:
    """Verify error list and snapshot."""

    def test_add_error(self) -> None:
        health = DashboardHealth()
        health.errors.append("Connection refused")
        assert len(health.errors) == 1
        assert health.errors[0] == "Connection refused"

    def test_multiple_errors(self) -> None:
        health = DashboardHealth()
        health.errors.append("err1")
        health.errors.append("err2")
        health.errors.append("err3")
        assert len(health.errors) == 3

    def test_snapshot_contains_error_count(self) -> None:
        health = DashboardHealth()
        health.errors.append("err1")
        snap = health.snapshot()
        assert snap["error_count"] == 1

    def test_snapshot_slices_to_last_10(self) -> None:
        health = DashboardHealth()
        for i in range(15):
            health.errors.append(f"error-{i}")
        snap = health.snapshot()
        assert len(snap["errors"]) == 10
        assert snap["errors"] == [
            "error-5", "error-6", "error-7", "error-8", "error-9",
            "error-10", "error-11", "error-12", "error-13", "error-14",
        ]

    def test_snapshot_error_count_total(self) -> None:
        health = DashboardHealth()
        for i in range(15):
            health.errors.append(f"error-{i}")
        snap = health.snapshot()
        assert snap["error_count"] == 15


class TestDashboardHealthSnapshot:
    """Verify snapshot() returns correct structure."""

    def test_snapshot_keys(self) -> None:
        health = DashboardHealth()
        snap = health.snapshot()
        assert set(snap.keys()) == {
            "status", "uptime_seconds", "websocket_clients",
            "errors", "error_count",
        }

    def test_snapshot_status_ok(self) -> None:
        health = DashboardHealth()
        assert health.snapshot()["status"] == "ok"

    def test_snapshot_uptime_positive(self) -> None:
        health = DashboardHealth()
        assert health.snapshot()["uptime_seconds"] >= 0

    def test_snapshot_websocket_clients(self) -> None:
        health = DashboardHealth()
        health.websocket_clients = 7
        assert health.snapshot()["websocket_clients"] == 7

    def test_snapshot_empty_errors(self) -> None:
        health = DashboardHealth()
        snap = health.snapshot()
        assert snap["errors"] == []
        assert snap["error_count"] == 0
