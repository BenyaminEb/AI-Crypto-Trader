"""Tests for RecoverySupervisor."""
from __future__ import annotations

import pytest
import pytest_asyncio

from crypto_trader.application.monitoring.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
)
from crypto_trader.application.monitoring.kill_switch import KillSwitch
from crypto_trader.application.monitoring.recovery_supervisor import (
    RecoverySupervisor,
)


class TestRecoverySupervisor:
    @pytest_asyncio.fixture
    async def supervisor(self) -> RecoverySupervisor:
        breakers = [
            CircuitBreaker("engine", failure_threshold=3),
            CircuitBreaker("router", failure_threshold=3),
        ]
        return RecoverySupervisor(breakers, KillSwitch())

    @pytest.mark.asyncio
    async def test_supervise_checks_all_breakers(
        self, supervisor: RecoverySupervisor
    ) -> None:
        result = await supervisor.supervise()
        assert result["total_breakers"] == 2
        assert result["open_breakers"] == 0
        assert not result["kill_switch_activated"]

    @pytest.mark.asyncio
    async def test_supervise_detects_open_breaker(self) -> None:
        breakers = [
            CircuitBreaker("engine", failure_threshold=1),
        ]
        breakers[0].record_failure()  # Opens
        supervisor = RecoverySupervisor(breakers, KillSwitch())
        result = await supervisor.supervise()
        assert result["open_breakers"] == 1
        assert "engine" in result["open_breaker_names"]

    @pytest.mark.asyncio
    async def test_recover_resets_breaker(self, supervisor: RecoverySupervisor) -> None:
        supervisor._breakers[0].record_failure()
        supervisor._breakers[0].record_failure()
        supervisor._breakers[0].record_failure()
        assert supervisor._breakers[0].state == CircuitState.OPEN

        result = await supervisor.recover("engine")
        assert result
        assert supervisor._breakers[0].state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_recover_unknown_component(
        self, supervisor: RecoverySupervisor
    ) -> None:
        result = await supervisor.recover("nonexistent")
        assert not result

    @pytest.mark.asyncio
    async def test_emergency_stop(self, supervisor: RecoverySupervisor) -> None:
        await supervisor.emergency_stop("Critical failure")
        assert supervisor._kill_switch.is_activated()
        assert supervisor._kill_switch.reason == "Critical failure"
