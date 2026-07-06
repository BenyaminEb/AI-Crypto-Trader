"""Health check endpoint.

Provides liveness and readiness probes for Kubernetes
and Docker health checks.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from crypto_trader.config.settings import get_settings
from crypto_trader.infrastructure.cache.redis_client import check_redis
from crypto_trader.infrastructure.database.engine import check_connection

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict:
    """Basic liveness probe."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/ready")
async def readiness_check() -> dict:
    """Readiness probe — checks all dependencies."""
    db_healthy = await check_connection()
    redis_healthy = await check_redis()

    all_healthy = all([db_healthy, redis_healthy])

    return {
        "status": "ok" if all_healthy else "degraded",
        "checks": {
            "database": "healthy" if db_healthy else "unhealthy",
            "redis": "healthy" if redis_healthy else "unhealthy",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
