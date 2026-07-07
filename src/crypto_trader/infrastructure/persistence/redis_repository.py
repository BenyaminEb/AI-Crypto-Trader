"""Redis repository for caching latest market state.

Stores latest values for high-frequency data types with TTL.
Reads happen via cache helpers; writes are managed here.

Key format: ``persistence:{data_type}:{exchange}:{symbol}``
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

logger = logging.getLogger("crypto_trader.persistence")


# Default TTLs in seconds
TICKER_TTL = 10
ORDERBOOK_TTL = 5
FUNDING_TTL = 120
OPEN_INTEREST_TTL = 120
LIQUIDATION_TTL = 60


def _redis_key(data_type: str, exchange: str, symbol: str) -> str:
    """Build a Redis key for a market data cache entry."""
    return f"persistence:{data_type}:{exchange}:{symbol}"


class RedisRepository:
    """Caches latest market data in Redis with TTL.

    Each data type has its own TTL appropriate for its update frequency.
    All operations are async and failure-tolerant.
    """

    def __init__(self, redis_client: Any) -> None:
        self._redis = redis_client

    async def set_ticker(
        self,
        exchange: str,
        symbol: str,
        data: dict[str, Any],
    ) -> None:
        """Cache latest ticker data."""
        key = _redis_key("ticker", exchange, symbol)
        await self._set_with_ttl(key, data, TICKER_TTL)

    async def set_orderbook(
        self,
        exchange: str,
        symbol: str,
        data: dict[str, Any],
    ) -> None:
        """Cache latest order book snapshot."""
        key = _redis_key("orderbook", exchange, symbol)
        await self._set_with_ttl(key, data, ORDERBOOK_TTL)

    async def set_funding_rate(
        self,
        exchange: str,
        symbol: str,
        data: dict[str, Any],
    ) -> None:
        """Cache latest funding rate."""
        key = _redis_key("funding", exchange, symbol)
        await self._set_with_ttl(key, data, FUNDING_TTL)

    async def set_open_interest(
        self,
        exchange: str,
        symbol: str,
        data: dict[str, Any],
    ) -> None:
        """Cache latest open interest."""
        key = _redis_key("open_interest", exchange, symbol)
        await self._set_with_ttl(key, data, OPEN_INTEREST_TTL)

    async def set_liquidation(
        self,
        exchange: str,
        symbol: str,
        data: dict[str, Any],
    ) -> None:
        """Cache latest liquidation event."""
        key = _redis_key("liquidation", exchange, symbol)
        await self._set_with_ttl(key, data, LIQUIDATION_TTL)

    async def get_ticker(
        self,
        exchange: str,
        symbol: str,
    ) -> dict[str, Any] | None:
        """Read cached ticker data."""
        key = _redis_key("ticker", exchange, symbol)
        return await self._get(key)

    async def get_orderbook(
        self,
        exchange: str,
        symbol: str,
    ) -> dict[str, Any] | None:
        """Read cached order book data."""
        key = _redis_key("orderbook", exchange, symbol)
        return await self._get(key)

    async def _set_with_ttl(
        self,
        key: str,
        data: dict[str, Any],
        ttl: int,
    ) -> None:
        """Serialize and cache data with TTL.

        Serialises timestamps to ISO format via default=str.
        """
        try:
            serialized = json.dumps(data, default=str)
            await self._redis.setex(key, ttl, serialized)
        except Exception:
            logger.exception("Redis cache write failed for key=%s", key)

    async def _get(self, key: str) -> dict[str, Any] | None:
        """Read and deserialize cached data."""
        try:
            raw = await self._redis.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except Exception:
            logger.exception("Redis cache read failed for key=%s", key)
            return None

    async def clear(self) -> None:
        """Clear all persistence keys from Redis."""
        try:
            cursor = 0
            deleted = 0
            while True:
                cursor, keys = await self._redis.scan(
                    cursor=cursor,
                    match="persistence:*",
                    count=100,
                )
                if keys:
                    await self._redis.delete(*keys)
                    deleted += len(keys)
                if cursor == 0:
                    break
            logger.debug("Cleared %d persistence keys from Redis", deleted)
        except Exception:
            logger.exception("Failed to clear Redis persistence keys")

    async def health(self) -> bool:
        """Check Redis connectivity via ping."""
        try:
            return await self._redis.ping()
        except Exception:
            return False
