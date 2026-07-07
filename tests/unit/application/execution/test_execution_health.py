"""Tests for ExecutionHealth."""
from __future__ import annotations

from crypto_trader.application.execution.execution_health import (
    ExecutionHealth,
)


class TestExecutionHealth:
    def test_set_healthy_marks_component_healthy(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("order_manager", "All orders processed")
        result = h.check("order_manager")
        assert result["status"] == "healthy"
        assert result["details"] == "All orders processed"
        assert result["error"] == ""

    def test_set_unhealthy_marks_component_unhealthy(self) -> None:
        h = ExecutionHealth()
        h.set_unhealthy("order_manager", "Order sync failed")
        result = h.check("order_manager")
        assert result["status"] == "unhealthy"
        assert result["error"] == "Order sync failed"

    def test_all_healthy_false_when_no_components(self) -> None:
        h = ExecutionHealth()
        assert not h.all_healthy()

    def test_all_healthy_true_when_all_healthy(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("comp_a")
        h.set_healthy("comp_b")
        assert h.all_healthy()

    def test_all_healthy_false_when_one_unhealthy(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("comp_a")
        h.set_unhealthy("comp_b", "error")
        assert not h.all_healthy()

    def test_unhealthy_components_lists_correctly(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("comp_a")
        h.set_unhealthy("comp_b", "err_b")
        h.set_unhealthy("comp_c", "err_c")
        unhealthy = h.unhealthy_components()
        assert "comp_b" in unhealthy
        assert "comp_c" in unhealthy
        assert "comp_a" not in unhealthy

    def test_check_returns_status_dict(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("router")
        status = h.check("router")
        assert "status" in status
        assert "details" in status
        assert "last_check" in status
        assert "error" in status

    def test_check_unknown_component(self) -> None:
        h = ExecutionHealth()
        status = h.check("nonexistent")
        assert status["status"] == "unknown"
        assert status["details"] == "Component not registered"

    def test_is_healthy_returns_false_for_unknown(self) -> None:
        h = ExecutionHealth()
        assert not h.is_healthy("nonexistent")

    def test_is_healthy_true(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("comp")
        assert h.is_healthy("comp")

    def test_is_healthy_false_for_unhealthy(self) -> None:
        h = ExecutionHealth()
        h.set_unhealthy("comp", "err")
        assert not h.is_healthy("comp")

    def test_all_checks_returns_all(self) -> None:
        h = ExecutionHealth()
        h.set_healthy("a")
        h.set_unhealthy("b", "err")
        checks = h.all_checks()
        assert "a" in checks
        assert "b" in checks
        assert len(checks) == 2
