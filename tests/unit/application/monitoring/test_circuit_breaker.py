"""Tests for CircuitBreaker."""
from __future__ import annotations

import time
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from crypto_trader.application.monitoring.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpen,
    CircuitState,
)


class TestCircuitBreaker:
    def test_initial_state_closed(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=3)
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0

    def test_record_failures_until_open(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=3)
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

    def test_success_resets_failures(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=3)
        cb.record_failure()
        cb.record_success()
        assert cb.failure_count == 0
        assert cb.state == CircuitState.CLOSED

    def test_reset_restores_closed(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=2)
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        cb.reset()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0

    def test_half_open_success_transitions_to_closed(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=1)
        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        cb._state = CircuitState.HALF_OPEN
        cb.record_success()
        assert cb.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_call_with_success(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=3)
        fn = AsyncMock(return_value="success")
        result = await cb.call(fn)
        assert result == "success"
        assert cb.failure_count == 0

    @pytest.mark.asyncio
    async def test_call_with_failure(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=1)
        fn = AsyncMock(side_effect=ValueError("fail"))
        with pytest.raises(ValueError):
            await cb.call(fn)
        assert cb.state == CircuitState.OPEN

    @pytest.mark.asyncio
    async def test_call_open_state_raises(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=1)
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        fn = AsyncMock(return_value="ok")
        with pytest.raises(CircuitBreakerOpen):
            await cb.call(fn)

    @pytest.mark.asyncio
    async def test_call_open_state_returns_fallback(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=1)
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        fn = AsyncMock(return_value="ok")
        result = await cb.call(fn, fallback="fallback_value")
        assert result == "fallback_value"
        fn.assert_not_called()

    @pytest.mark.asyncio
    async def test_call_with_fallback_on_exception(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=3)
        fn = AsyncMock(side_effect=ValueError("fail"))
        result = await cb.call(fn, fallback="safe")
        assert result == "safe"

    def test_repr(self) -> None:
        cb = CircuitBreaker("test", failure_threshold=3)
        r = repr(cb)
        assert "test" in r
        assert "closed" in r

    def test_name_property(self) -> None:
        cb = CircuitBreaker("test_breaker", failure_threshold=3)
        assert cb.name == "test_breaker"


class TestCircuitBreakerOpen:
    def test_exception_message(self) -> None:
        exc = CircuitBreakerOpen("my_component")
        assert "my_component" in str(exc)
        assert exc.component == "my_component"
