"""Persistence Layer — stores canonical market data.

Provides Redis caching for latest market state and PostgreSQL
storage for historical time-series data.

Components
----------
- PersistenceManager — lifecycle orchestration
- PersistenceWorker — Event Bus subscriber, writes to both backends
- RedisRepository — latest value cache with TTL
- PostgresRepository — batch historical inserts
- PersistenceHealth — health tracking for both backends
"""
from __future__ import annotations

from crypto_trader.infrastructure.persistence.persistence_manager import (
    PersistenceManager,
)
from crypto_trader.infrastructure.persistence.persistence_health import (
    BackendHealth,
    PersistenceHealth,
)
from crypto_trader.infrastructure.persistence.persistence_worker import (
    PersistenceWorker,
)
from crypto_trader.infrastructure.persistence.postgres_repository import (
    PostgresRepository,
)
from crypto_trader.infrastructure.persistence.redis_repository import (
    RedisRepository,
)

__all__ = [
    "PersistenceManager",
    "PersistenceWorker",
    "PersistenceHealth",
    "BackendHealth",
    "RedisRepository",
    "PostgresRepository",
]
