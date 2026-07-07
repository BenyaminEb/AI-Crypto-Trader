"""Circuit breaker — failure detection and automatic recovery.

States:
    CLOSED    — normal operation, requests pass through
    OPEN      — failure threshold exceeded, requests rejected
    HALF_OPEN — testing if service has recovered
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Callable


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Protects downstream components from cascading failures.

    Args:
        name: Component name for logging/identification.
        failure_threshold: Consecutive failures before opening.
        recovery_timeout: Seconds in OPEN state before HALF_OPEN.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
    ) -> None:
        self._name = name
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._state: CircuitState = CircuitState.CLOSED
        self._failure_count: int = 0
        self._last_failure_time: float = 0.0

    async def call(
        self,
        fn: Callable[..., Any],
        *args: Any,
        fallback: Any = None,
        **kwargs: Any,
    ) -> Any:
        """Execute fn through the circuit breaker.

        If circuit is OPEN, returns fallback (or raises CircuitBreakerOpen).
        If circuit is HALF_OPEN, allows one request to test recovery.
        """
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._last_failure_time >= self._recovery_timeout:
                self._state = CircuitState.HALF_OPEN
            else:
                if fallback is not None:
                    return fallback
                raise CircuitBreakerOpen(self._name)

        try:
            result = await fn(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            if fallback is not None:
                return fallback
            raise

    def record_success(self) -> None:
        """Record a successful call — resets failure count."""
        self._failure_count = 0
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record a failed call — may open the circuit."""
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self._failure_threshold:
            self._state = CircuitState.OPEN

    @property
    def name(self) -> str:
        return self._name

    @property
    def state(self) -> CircuitState:
        return self._state

    @property
    def failure_count(self) -> int:
        return self._failure_count

    def reset(self) -> None:
        """Reset to closed state with zero failures."""
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time = 0.0

    def __repr__(self) -> str:
        return (
            f"CircuitBreaker(name={self._name}, state={self._state.value}, "
            f"failures={self._failure_count}/{self._failure_threshold})"
        )


class CircuitBreakerOpen(Exception):
    """Raised when the circuit breaker rejects a call."""

    def __init__(self, name: str) -> None:
        self.component = name
        super().__init__(f"Circuit breaker open for '{name}'")
