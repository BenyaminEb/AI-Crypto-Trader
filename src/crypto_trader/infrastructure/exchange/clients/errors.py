"""Exchange client exception hierarchy.

All HTTP-related errors raised by exchange clients are instances of
one of these classes. Raw ``httpx`` exceptions are **never** exposed
to callers — they are caught and re-raised as domain exceptions.

This ensures the adapter layer (and everything above it) depends on
domain-level abstractions, not on transport-level details.
"""

from __future__ import annotations


class ExchangeClientError(Exception):
    """Base exception for all exchange client errors."""

    def __init__(self, message: str, exchange: str = "") -> None:
        self.exchange = exchange
        super().__init__(message)


class ExchangeError(ExchangeClientError):
    """Generic exchange API error (non-HTTP or unmapped)."""


class NetworkError(ExchangeClientError):
    """Network-level failure (DNS, connection refused, reset, etc.)."""


class TimeoutError(ExchangeClientError):
    """Request timed out."""


class RateLimitError(ExchangeClientError):
    """HTTP 429 — rate limit exceeded.

    Carries the ``retry_after`` value if the exchange provides it.
    """

    def __init__(
        self, message: str, exchange: str = "", retry_after: float | None = None
    ) -> None:
        self.retry_after = retry_after
        super().__init__(message, exchange=exchange)


class AuthenticationError(ExchangeClientError):
    """Authentication failure (invalid or missing API key/secret)."""


class ExchangeUnavailableError(ExchangeClientError):
    """Exchange is unavailable (HTTP 5xx, maintenance, etc.)."""


class InvalidResponseError(ExchangeClientError):
    """Malformed or unexpected response payload."""
