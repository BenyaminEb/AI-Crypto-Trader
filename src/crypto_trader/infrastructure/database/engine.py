"""SQLAlchemy async engine and session factory.

Configures the database connection pool and async session
management for PostgreSQL.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import MetaData, text as sa_text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from crypto_trader.config.settings import get_settings

logger = logging.getLogger("crypto_trader.db")

# Naming convention for constraints
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=NAMING_CONVENTION)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None

_RETRY_ATTEMPTS = 3
_RETRY_DELAY = 1.0  # seconds


def get_database_url() -> str:
    """Construct the async database URL from settings."""
    settings = get_settings()
    return (
        f"postgresql+asyncpg://{settings.POSTGRES_USER}"
        f":{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_HOST}"
        f":{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )


def create_engine() -> AsyncEngine:
    """Create the SQLAlchemy async engine."""
    settings = get_settings()
    url = get_database_url()

    engine_kwargs: dict[str, Any] = {
        "url": url,
        "pool_size": settings.POSTGRES_POOL_SIZE,
        "max_overflow": settings.POSTGRES_MAX_OVERFLOW,
        "pool_timeout": settings.POSTGRES_POOL_TIMEOUT,
        "pool_pre_ping": True,
        "pool_recycle": 3600,
        "echo": settings.POSTGRES_ECHO,
        "json_deserializer": lambda x: x,
        "connect_args": {
            "statement_cache_size": 0,
            "server_settings": {
                "search_path": settings.POSTGRES_SCHEMA,
            },
        },
    }

    return create_async_engine(**engine_kwargs)


def get_engine() -> AsyncEngine:
    """Get or create the singleton async engine."""
    global _engine
    if _engine is None:
        _engine = create_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get or create the singleton session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def create_session() -> AsyncSession:
    """Create a new async session."""
    factory = get_session_factory()
    return factory()


@asynccontextmanager
async def session_context() -> AsyncIterator[AsyncSession]:
    """Context manager for a database session."""
    session = await create_session()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def close_engine() -> None:
    """Dispose of the engine connection pool."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


async def check_connection() -> bool:
    """Verify database connectivity."""
    try:
        async with session_context() as session:
            await session.execute(
                __import__("sqlalchemy").text("SELECT 1")
            )
            return True
    except Exception:
        return False


async def initialize_engine_with_retry() -> AsyncEngine:
    """Create the engine with retry logic for startup resilience."""
    for attempt in range(1, _RETRY_ATTEMPTS + 1):
        try:
            engine = create_engine()
            async with engine.connect() as conn:
                await conn.execute(sa_text("SELECT 1"))
            logger.info("Database connection established (attempt %d/%d)", attempt, _RETRY_ATTEMPTS)
            return engine
        except OperationalError as e:
            if attempt < _RETRY_ATTEMPTS:
                wait = _RETRY_DELAY * (2 ** (attempt - 1))  # exponential backoff
                logger.warning(
                    "Database connection attempt %d/%d failed: %s. Retrying in %.1fs...",
                    attempt, _RETRY_ATTEMPTS, e, wait,
                )
                await asyncio.sleep(wait)
            else:
                logger.error("All %d database connection attempts failed.", _RETRY_ATTEMPTS)
                raise
        except Exception:
            logger.exception("Unexpected error during database engine initialization")
            raise
