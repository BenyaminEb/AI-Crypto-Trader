"""Collector worker.

A ``CollectorWorker`` is responsible for a single (exchange, symbol,
data_type) combination. It:

1. Calls the exchange client's data method
2. Passes the raw payload to the normalizer
3. Returns the canonical model

Workers are short-lived — one poll cycle per invocation.
The ``MarketDataCollector`` manages the scheduling and lifecycle.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from crypto_trader.application.market.collector.health import CollectorHealth
from crypto_trader.application.market.collector.normalizer import DataNormalizer
from crypto_trader.domain.market.models.models import (
    FundingRate,
    OHLCV,
    OpenInterest,
    OrderBook,
    Ticker,
    Trade,
)
from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient

logger = logging.getLogger("crypto_trader.collector.worker")


class CollectorWorker:
    """Executes a single poll cycle for one (exchange, symbol, data type).

    Args:
        data_type: The type of data to collect (``"ticker"``, ``"orderbook"``, etc.).
        client: The exchange client to use.
        normalizer: The normalizer to convert raw payloads.
        health: Health tracker for this worker.
        max_retries: Max retry attempts per poll.
        retry_delay: Delay between retries in seconds.
    """

    def __init__(
        self,
        data_type: str,
        client: BaseExchangeClient,
        normalizer: DataNormalizer,
        health: CollectorHealth,
        max_retries: int = 3,
        retry_delay: float = 0.5,
    ) -> None:
        self._data_type = data_type
        self._client = client
        self._normalizer = normalizer
        self._health = health
        self._max_retries = max_retries
        self._retry_delay = retry_delay

    # ── Public API ───────────────────────────────────────────────

    @property
    def health(self) -> CollectorHealth:
        return self._health

    async def poll_ticker(self, symbol: str) -> Ticker | None:
        """Poll a single ticker."""
        return await self._poll_with_retry(
            "ticker",
            symbol,
            lambda: self._client.fetch_ticker(symbol),
            lambda raw: self._normalizer.normalize_ticker(
                raw, self._client.config.exchange_name, symbol
            ),
        )

    async def poll_orderbook(self, symbol: str, limit: int = 100) -> OrderBook | None:
        """Poll an order book snapshot."""
        return await self._poll_with_retry(
            "orderbook",
            symbol,
            lambda: self._client.fetch_orderbook(symbol, limit),
            lambda raw: self._normalizer.normalize_orderbook(
                raw, self._client.config.exchange_name, symbol
            ),
        )

    async def poll_trades(self, symbol: str, limit: int = 100) -> list[Trade] | None:
        """Poll recent trades."""
        return await self._poll_with_retry(
            "trades",
            symbol,
            lambda: self._client.fetch_recent_trades(symbol, limit),
            lambda raw: self._normalizer.normalize_trades(
                raw, self._client.config.exchange_name, symbol
            ),
        )

    async def poll_ohlcv(
        self, symbol: str, timeframe: str = "1m", limit: int = 100
    ) -> list[OHLCV] | None:
        """Poll OHLCV candlestick data."""
        return await self._poll_with_retry(
            "ohlcv",
            symbol,
            lambda: self._client.fetch_ohlcv(symbol, timeframe, limit),
            lambda raw: self._normalizer.normalize_ohlcv(
                raw, self._client.config.exchange_name, symbol, timeframe
            ),
        )

    async def poll_funding_rate(self, symbol: str) -> FundingRate | None:
        """Poll funding rate."""
        return await self._poll_with_retry(
            "funding_rate",
            symbol,
            lambda: self._client.fetch_funding_rate(symbol),
            lambda raw: self._normalizer.normalize_funding_rate(
                raw, self._client.config.exchange_name, symbol
            ),
        )

    async def poll_open_interest(self, symbol: str) -> OpenInterest | None:
        """Poll open interest."""
        return await self._poll_with_retry(
            "open_interest",
            symbol,
            lambda: self._client.fetch_open_interest(symbol),
            lambda raw: self._normalizer.normalize_open_interest(
                raw, self._client.config.exchange_name, symbol
            ),
        )

    # ── Internal ─────────────────────────────────────────────────

    async def _poll_with_retry(
        self,
        data_type: str,
        symbol: str,
        fetch_fn: Any,
        normalize_fn: Any,
    ) -> Any:
        """Execute a poll with retry logic.

        Tries the fetch → normalise pipeline up to ``max_retries``
        times. Records success/failure in health metrics.
        """
        last_error: str = ""
        start = time.monotonic()

        for attempt in range(1, self._max_retries + 1):
            try:
                raw = await fetch_fn()
                if raw is None:
                    raise ValueError(f"Empty response from {self._client.config.exchange_name}")

                result = await normalize_fn(raw)
                elapsed = time.monotonic() - start
                self._health.record_success(elapsed)
                return result

            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    "[%s] %s %s attempt %d/%d failed: %s",
                    self._client.config.exchange_name,
                    data_type,
                    symbol,
                    attempt,
                    self._max_retries,
                    last_error,
                )
                if attempt < self._max_retries:
                    import asyncio
                    await asyncio.sleep(self._retry_delay)

        elapsed = time.monotonic() - start
        self._health.record_failure(last_error, elapsed)
        return None
