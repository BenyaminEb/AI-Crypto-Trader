"""Base exchange HTTP client.

``BaseExchangeClient`` provides the shared HTTP infrastructure that
every exchange-specific client inherits:

- Connection pooling via ``httpx.AsyncClient``
- Configurable timeouts, keep-alive, and retries
- Exponential backoff with jitter
- Token-bucket rate limiting
- Structured error mapping (no raw ``httpx`` exceptions escape)
- Reusable authentication hook for request signing

Concrete exchange clients (``ToobitClient``, ``MexcClient``, etc.)
extend this class and implement the public API methods (``ping()``,
``load_markets()``, ``fetch_ticker()``, etc.) by calling ``_request()``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, ClassVar

import httpx

from crypto_trader.infrastructure.exchange.clients.config import ExchangeClientConfig
from crypto_trader.infrastructure.exchange.clients.errors import (
    AuthenticationError,
    ExchangeError,
    ExchangeUnavailableError,
    InvalidResponseError,
    NetworkError,
    RateLimitError,
    TimeoutError,
)

logger = logging.getLogger("crypto_trader.exchange.clients")


# ────────────────────────────────────────────────────────────────
# Rate limiter — token bucket (thread-safe for async)
# ────────────────────────────────────────────────────────────────


class _TokenBucket:
    """Async-safe token bucket rate limiter."""

    def __init__(self, capacity: int, refill_rate: float) -> None:
        self._capacity = float(capacity)
        self._tokens = float(capacity)
        self._refill_rate = refill_rate
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> float:
        """Wait for a token and return the wait time (0 if immediate)."""
        async with self._lock:
            self._refill()
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return 0.0
            wait = (1.0 - self._tokens) / self._refill_rate
            self._tokens = 0.0
            return wait

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self._capacity, self._tokens + elapsed * self._refill_rate)
        self._last_refill = now


# ────────────────────────────────────────────────────────────────
# Base client
# ────────────────────────────────────────────────────────────────


@dataclass
class _RetryState:
    """Internal retry bookkeeping."""

    attempt: int = 0
    last_error: str = ""


class BaseExchangeClient(ABC):
    """Abstract base for all exchange HTTP clients.

    Subclasses must implement the public API methods (``ping``,
    ``load_markets``, ``fetch_ticker``, etc.) by calling ``self._request()``.
    """

    # Subclasses override this
    BASE_URL: ClassVar[str] = ""

    def __init__(self, config: ExchangeClientConfig) -> None:
        self._config = config
        self._http: httpx.AsyncClient | None = None
        self._rate_limiter = _TokenBucket(
            capacity=config.rate_limit_requests,
            refill_rate=config.rate_limit_requests / max(config.rate_limit_window, 1.0),
        )
        self._closed = False

    # ── Lifecycle ───────────────────────────────────────────────

    async def __aenter__(self) -> BaseExchangeClient:
        await self._ensure_client()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()

    async def close(self) -> None:
        """Release the HTTP client and its connection pool."""
        if self._closed:
            return
        self._closed = True
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    # ── HTTP infrastructure ─────────────────────────────────────

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Lazy-init the HTTP client (pool lives for the client lifetime)."""
        if self._http is None or self._http.is_closed:
            timeout = httpx.Timeout(
                self._config.timeout,
                connect=self._config.timeout,
                read=self._config.timeout,
                write=self._config.timeout,
                pool=self._config.timeout,
            )
            limits = httpx.Limits(
                max_keepalive_connections=10,
                max_connections=20,
                keepalive_expiry=30.0,
            )
            headers = {
                "User-Agent": self._config.user_agent,
                "Accept": "application/json",
                **self._config.headers,
            }
            self._http = httpx.AsyncClient(
                timeout=timeout,
                limits=limits,
                headers=headers,
            )
            self._closed = False
        return self._http

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        signed: bool = False,
        base_url: str | None = None,
    ) -> Any:
        """Send an HTTP request with retry, backoff, and rate limiting.

        Args:
            method: HTTP method (``"GET"``, ``"POST"``, etc.).
            path: URL path (e.g. ``"/api/v3/ticker/24hr"``).
            params: Query-string parameters.
            json_body: JSON-serialisable request body.
            signed: If ``True``, apply exchange-specific authentication.
            base_url: Override the default base URL.

        Returns:
            Parsed JSON response (dict or list).

        Raises:
            NetworkError: On connection / DNS failures.
            TimeoutError: On request timeout.
            RateLimitError: On HTTP 429.
            AuthenticationError: On HTTP 401/403.
            ExchangeUnavailableError: On HTTP 5xx.
            InvalidResponseError: On malformed JSON.
            ExchangeError: On any other exchange error.
        """
        client = await self._ensure_client()
        url = (base_url or self._config.base_url).rstrip("/") + path
        retry = _RetryState()

        while retry.attempt <= self._config.retry_count:
            retry.attempt += 1

            # Rate-limit wait
            wait = await self._rate_limiter.acquire()
            if wait > 0:
                logger.debug("Rate limit wait: %.2fs for %s", wait, self._config.exchange_name)
                await asyncio.sleep(wait)

            try:
                request_args = self._build_request_args(method, url, params, json_body, signed)
                response = await client.request(**request_args)

            except httpx.TimeoutException as exc:
                retry.last_error = f"Timeout: {exc}"
                logger.warning("[%s] %s attempt %d: %s", self._config.exchange_name, method, retry.attempt, retry.last_error)
                if retry.attempt > self._config.retry_count:
                    raise TimeoutError(retry.last_error, exchange=self._config.exchange_name) from exc
                await self._backoff(retry.attempt)
                continue

            except httpx.NetworkError as exc:
                retry.last_error = f"NetworkError: {exc}"
                logger.warning("[%s] %s attempt %d: %s", self._config.exchange_name, method, retry.attempt, retry.last_error)
                if retry.attempt > self._config.retry_count:
                    raise NetworkError(retry.last_error, exchange=self._config.exchange_name) from exc
                await self._backoff(retry.attempt)
                continue

            # ── Map HTTP status to domain exceptions ──────────────
            if response.status_code == 429:
                retry_after = self._parse_retry_after(response)
                raise RateLimitError(
                    f"Rate limit exceeded for {self._config.exchange_name} "
                    f"(retry after {retry_after}s)",
                    exchange=self._config.exchange_name,
                    retry_after=retry_after,
                )

            if response.status_code == 401 or response.status_code == 403:
                raise AuthenticationError(
                    f"Authentication failed for {self._config.exchange_name} "
                    f"(HTTP {response.status_code})",
                    exchange=self._config.exchange_name,
                )

            if 500 <= response.status_code < 600:
                retry.last_error = f"HTTP {response.status_code}"
                logger.warning("[%s] %s attempt %d: Server error %s", self._config.exchange_name, method, retry.attempt, response.status_code)
                if retry.attempt > self._config.retry_count:
                    raise ExchangeUnavailableError(
                        f"Exchange {self._config.exchange_name} returned HTTP {response.status_code}",
                        exchange=self._config.exchange_name,
                    )
                await self._backoff(retry.attempt)
                continue

            # Non-2xx but not a mapped code
            if response.status_code >= 400:
                try:
                    body = response.json()
                except Exception:
                    body = response.text
                raise ExchangeError(
                    f"Exchange {self._config.exchange_name} returned HTTP {response.status_code}: {body}",
                    exchange=self._config.exchange_name,
                )

            # ── Success: parse JSON ──────────────────────────────
            try:
                return response.json()
            except json.JSONDecodeError as exc:
                raise InvalidResponseError(
                    f"Invalid JSON response from {self._config.exchange_name}: {exc}",
                    exchange=self._config.exchange_name,
                ) from exc

        # Should not reach here
        raise ExchangeError(
            f"Request failed after {self._config.retry_count} retries: {retry.last_error}",
            exchange=self._config.exchange_name,
        )

    def _build_request_args(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None,
        json_body: dict[str, Any] | None,
        signed: bool,
    ) -> dict[str, Any]:
        """Build the keyword arguments for ``httpx.AsyncClient.request``.

        Subclasses can override this to inject authentication headers
        or modify the request before it is sent.
        """
        args: dict[str, Any] = {
            "method": method,
            "url": url,
        }
        if params:
            args["params"] = params
        if json_body is not None:
            args["json"] = json_body
        if signed:
            self._sign(args)
        return args

    def _sign(self, args: dict[str, Any]) -> None:
        """Sign the request (placeholder for subclasses).

        Subclasses that require request signing (API key + signature)
        should override this method to add the necessary headers or
        query parameters.

        The default implementation adds a basic API key header.
        """
        if self._config.api_key:
            args.setdefault("headers", {})
            args["headers"]["X-MBX-APIKEY"] = self._config.api_key  # type: ignore[union-attr]

    # ── Retry helpers ────────────────────────────────────────────

    async def _backoff(self, attempt: int) -> None:
        """Sleep with exponential backoff + jitter."""
        delay = min(
            self._config.retry_backoff_base * (2 ** (attempt - 1)),
            self._config.retry_backoff_max,
        )
        jitter = delay * random.uniform(0, 0.5)
        await asyncio.sleep(delay + jitter)

    @staticmethod
    def _parse_retry_after(response: httpx.Response) -> float | None:
        """Extract the ``Retry-After`` header value."""
        val = response.headers.get("Retry-After")
        if val is None:
            return None
        try:
            return float(val)
        except ValueError:
            return None

    # ── Public API methods (implemented by subclasses) ───────────

    @abstractmethod
    async def ping(self) -> dict[str, Any]:
        """Check exchange connectivity.

        Returns the raw exchange response.
        """

    @abstractmethod
    async def server_time(self) -> dict[str, Any]:
        """Fetch the exchange server time.

        Returns the raw exchange response.
        """

    @abstractmethod
    async def load_markets(self) -> list[dict[str, Any]]:
        """Fetch all available trading pairs.

        Returns raw exchange payload (list of market dicts).
        """

    @abstractmethod
    async def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        """Fetch the 24-hour ticker for a symbol.

        Returns raw exchange payload.
        """

    @abstractmethod
    async def fetch_ohlcv(
        self, symbol: str, interval: str = "1m", limit: int = 100
    ) -> list[list[Any]]:
        """Fetch OHLCV candlestick data.

        Returns raw exchange payload (list of candle lists).
        """

    @abstractmethod
    async def fetch_orderbook(self, symbol: str, limit: int = 100) -> dict[str, Any]:
        """Fetch the order book for a symbol.

        Returns raw exchange payload.
        """

    @abstractmethod
    async def fetch_recent_trades(self, symbol: str, limit: int = 100) -> list[dict[str, Any]]:
        """Fetch recent public trades.

        Returns raw exchange payload (list of trade dicts).
        """

    @abstractmethod
    async def fetch_funding_rate(self, symbol: str) -> dict[str, Any]:
        """Fetch the current funding rate.

        Returns raw exchange payload.
        """

    @abstractmethod
    async def fetch_open_interest(self, symbol: str) -> dict[str, Any]:
        """Fetch the current open interest.

        Returns raw exchange payload.
        """

    # ── Properties ───────────────────────────────────────────────

    @property
    def config(self) -> ExchangeClientConfig:
        """The client's configuration."""
        return self._config
