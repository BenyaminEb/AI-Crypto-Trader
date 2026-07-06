"""Application lifespan handler.

Manages startup and shutdown of async resources.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from crypto_trader.config.settings import get_settings
from crypto_trader.infrastructure.cache.redis_client import close_redis
from crypto_trader.infrastructure.database.engine import close_engine
from crypto_trader.infrastructure.exchange.registry import load_all_exchanges
from crypto_trader.infrastructure.logging.logger import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifecycle handler.

    Startup:
        1. Configure logging
        2. Initialize database engine
        3. Initialize Redis connection
        4. Load exchange adapters via PluginLoader

    Shutdown:
        1. Close database connections
        2. Close Redis connections
    """
    settings = get_settings()

    # ── Startup ──────────────────────────────────────────────────
    setup_logging(
        env=settings.APP_ENV,
        log_level=settings.log_level,
    )
    app.state.settings = settings

    # Discover and register all exchange adapters
    exchange_count = load_all_exchanges()
    app.state.exchange_count = exchange_count

    yield

    # ── Shutdown ─────────────────────────────────────────────────
    await close_engine()
    await close_redis()
