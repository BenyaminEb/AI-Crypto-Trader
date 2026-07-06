"""Exchange client configuration.

Every exchange client is configured via an ``ExchangeClientConfig``
dataclass. Defaults are provided for every field so that only
the values that differ from the defaults need to be specified.

Configuration is read from ``AppSettings`` at startup and passed
into clients via the factory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar


@dataclass(frozen=True)
class ExchangeClientConfig:
    """Configuration for a single exchange client.

    Attributes:
        exchange_name: Lowercase exchange identifier (e.g. ``"toobit"``).
        api_key: API key for authenticated endpoints.
        api_secret: API secret for signing requests.
        base_url: Base REST API URL (testnet or production).
        ws_url: Base WebSocket URL (optional, for future use).
        timeout: Request timeout in seconds.
        retry_count: Maximum number of retries on transient failures.
        retry_backoff_base: Base delay in seconds for exponential backoff.
        retry_backoff_max: Maximum delay in seconds between retries.
        rate_limit_requests: Maximum requests per time window.
        rate_limit_window: Rate-limit window in seconds.
        testnet: Whether to use the testnet environment.
        headers: Additional HTTP headers to send with every request.
        user_agent: User-Agent header value.
    """

    exchange_name: str = ""
    api_key: str = ""
    api_secret: str = ""
    base_url: str = ""
    ws_url: str = ""
    timeout: float = 30.0
    retry_count: int = 3
    retry_backoff_base: float = 1.0
    retry_backoff_max: float = 30.0
    rate_limit_requests: int = 1200
    rate_limit_window: float = 60.0
    testnet: bool = True
    headers: dict[str, str] = field(default_factory=dict)
    user_agent: str = "AI-Crypto-Trader/0.1.0"

    # ── Well-known exchange configurations ───────────────────────

    TOOBIT: ClassVar[dict] = {
        "exchange_name": "toobit",
        "base_url": "https://api.toobit.com",
        "ws_url": "wss://ws.toobit.com",
        "rate_limit_requests": 1200,
    }

    MEXC: ClassVar[dict] = {
        "exchange_name": "mexc",
        "base_url": "https://api.mexc.com",
        "ws_url": "wss://wbs.mexc.com",
        "rate_limit_requests": 1200,
    }

    BITUNIX: ClassVar[dict] = {
        "exchange_name": "bitunix",
        "base_url": "https://api.bitunix.com",
        "ws_url": "wss://ws.bitunix.com",
        "rate_limit_requests": 600,
    }

    LBANK: ClassVar[dict] = {
        "exchange_name": "lbank",
        "base_url": "https://api.lbank.info",
        "ws_url": "wss://ws.lbank.info",
        "rate_limit_requests": 600,
    }

    KCEX: ClassVar[dict] = {
        "exchange_name": "kcex",
        "base_url": "https://api.kcex.com",
        "ws_url": "wss://ws.kcex.com",
        "rate_limit_requests": 300,
    }

    OURBIT: ClassVar[dict] = {
        "exchange_name": "ourbit",
        "base_url": "https://api.ourbit.com",
        "ws_url": "wss://ws.ourbit.com",
        "rate_limit_requests": 600,
    }

    @classmethod
    def for_exchange(cls, name: str, **overrides: str | float | bool | dict) -> ExchangeClientConfig:
        """Create a config for a named exchange with optional overrides.

        Args:
            name: Lowercase exchange name (``"toobit"``, ``"mexc"``, etc.).
            **overrides: Any field to override (e.g. ``api_key=...``).

        Returns:
            A frozen ``ExchangeClientConfig`` instance.
        """
        defaults: dict = getattr(cls, name.upper(), {})
        merged = dict(defaults)
        merged.update(overrides)
        merged.setdefault("exchange_name", name)
        return cls(**merged)
