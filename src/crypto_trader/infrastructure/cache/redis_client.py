"""Redis client factory and connection management.

Provides async Redis connections with retry logic,
connection pooling, and health checks.
"""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis

from crypto_trader.config.settings import get_settings

_redis_client: Redis | None = None


def get_redis_url() -> str:
    """Construct the Redis connection URL from settings."""
    settings = get_settings()
    password = settings.REDIS_PASSWORD
    if password:
        return f"redis://:{password}@{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"
    return f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"


async def create_redis_client() -> Redis:
    """Create and configure a Redis async client."""
    settings = get_settings()
    return await aioredis.from_url(
        get_redis_url(),
        encoding="utf-8",
        decode_responses=True,
        socket_timeout=settings.REDIS_SOCKET_TIMEOUT,
        socket_connect_timeout=settings.REDIS_SOCKET_CONNECT_TIMEOUT,
        retry_on_timeout=True,
        health_check_interval=30,
    )


async def get_redis() -> Redis:
    """Get or create the singleton Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = await create_redis_client()
    return _redis_client


async def close_redis() -> None:
    """Close the Redis connection."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.close()
        _redis_client = None


async def check_redis() -> bool:
    """Verify Redis connectivity."""
    try:
        redis = await get_redis()
        return await redis.ping()
    except Exception:
        return False


# ── Cache helpers ──────────────────────────────────────────────

async def cache_get(key: str) -> Any | None:
    """Get a cached value by key."""
    redis = await get_redis()
    value = await redis.get(key)
    if value is None:
        return None
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return value


async def cache_set(
    key: str,
    value: Any,
    ttl_seconds: int = 300,
) -> None:
    """Set a cached value with TTL."""
    redis = await get_redis()
    serialized = json.dumps(value, default=str)
    await redis.setex(key, ttl_seconds, serialized)


async def cache_delete(key: str) -> None:
    """Delete a cached value."""
    redis = await get_redis()
    await redis.delete(key)


async def cache_delete_pattern(pattern: str) -> int:
    """Delete all keys matching a glob pattern."""
    redis = await get_redis()
    keys = await redis.keys(pattern)
    if keys:
        return await redis.delete(*keys)
    return 0
