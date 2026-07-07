"""PersistenceManager — orchestrates lifecycle of persistence layer.

Manages startup, shutdown, and health of the entire persistence stack.
"""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.infrastructure.message_bus.bus import EventBus
from crypto_trader.infrastructure.persistence.persistence_health import (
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

logger = logging.getLogger("crypto_trader.persistence")


class PersistenceManager:
    """Orchestrates the Persistence Layer lifecycle.

    Usage::

        manager = PersistenceManager(
            bus=event_bus,
            redis_repo=redis_repo,
            postgres_repo=postgres_repo,
        )
        await manager.start()
        # ... application runs ...
        await manager.stop()
    """

    def __init__(
        self,
        bus: EventBus,
        redis_repo: RedisRepository,
        postgres_repo: PostgresRepository,
        health: PersistenceHealth | None = None,
        batch_flush_size: int = 100,
        batch_flush_interval: float = 5.0,
    ) -> None:
        self._bus = bus
        self._redis_repo = redis_repo
        self._postgres_repo = postgres_repo
        self._health = health or PersistenceHealth()
        self._worker = PersistenceWorker(
            bus=bus,
            redis_repo=redis_repo,
            postgres_repo=postgres_repo,
            health=self._health,
            batch_flush_size=batch_flush_size,
            batch_flush_interval=batch_flush_interval,
        )

    @property
    def health(self) -> PersistenceHealth:
        """Current health state."""
        return self._health

    async def start(self) -> None:
        """Start the persistence layer.

        Subscribes to Event Bus and begins buffering writes.
        """
        await self._worker.start()
        logger.info("Persistence manager started")

    async def stop(self) -> None:
        """Stop the persistence layer.

        Flushes remaining batches and unsubscribes from Event Bus.
        """
        await self._worker.stop()
        logger.info("Persistence manager stopped")

    def health_dict(self) -> dict[str, Any]:
        """Return health state as a dict for diagnostics."""
        return self._health.to_dict()
