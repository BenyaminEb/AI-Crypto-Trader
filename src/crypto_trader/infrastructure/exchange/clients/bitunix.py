"""Bitunix exchange HTTP client.

Returns raw exchange payloads — no normalisation, no business logic.
Bitunix uses a REST API that is largely compatible with the Binance API spec.
"""

from __future__ import annotations

from typing import Any

from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient


class BitunixClient(BaseExchangeClient):
    """HTTP client for the Bitunix exchange API."""

    async def ping(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v3/ping")

    async def server_time(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v3/time")

    async def load_markets(self) -> list[dict[str, Any]]:
        result = await self._request("GET", "/api/v3/exchangeInfo")
        return result.get("symbols", result) if isinstance(result, dict) else result  # type: ignore[return-value]

    async def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        return await self._request("GET", "/api/v3/ticker/24hr", params={"symbol": symbol})

    async def fetch_ohlcv(
        self, symbol: str, interval: str = "1m", limit: int = 100
    ) -> list[list[Any]]:
        return await self._request(
            "GET", "/api/v3/klines",
            params={"symbol": symbol, "interval": interval, "limit": limit},
        )

    async def fetch_orderbook(self, symbol: str, limit: int = 100) -> dict[str, Any]:
        return await self._request(
            "GET", "/api/v3/depth",
            params={"symbol": symbol, "limit": limit},
        )

    async def fetch_recent_trades(self, symbol: str, limit: int = 100) -> list[dict[str, Any]]:
        return await self._request(
            "GET", "/api/v3/trades",
            params={"symbol": symbol, "limit": limit},
        )

    async def fetch_funding_rate(self, symbol: str) -> dict[str, Any]:
        return await self._request(
            "GET", "/api/v3/fundingRate",
            params={"symbol": symbol},
        )

    async def fetch_open_interest(self, symbol: str) -> dict[str, Any]:
        return await self._request(
            "GET", "/api/v3/openInterest",
            params={"symbol": symbol},
        )
