"""Collector manager.

The ``CollectorManager`` is the top-level orchestration component
for the entire collector subsystem.

It bridges the collector layer with the application lifecycle
(startup/shutdown) and provides a single entry point for
controlling all data collection.
"""

from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.market.collector.config import CollectorManagerConfig
from crypto_trader.application.market.collector.normalizer import DataNormalizer
from crypto_trader.application.market.collector.scheduler import CollectorScheduler
from crypto_trader.infrastructure.exchange.clients.registry import ExchangeClientFactory

logger = logging.getLogger("crypto_trader.collector.manager")


class CollectorManager:
    """Top-level manager for the market data collector subsystem.

    Wires together the scheduler, factory, and normalizers.
    Designed to be started during application startup and stopped
    during shutdown.

    Args:
        config: Manager configuration.
        client_factory: Factory for creating exchange clients.
        normalizers: Dict mapping exchange name → ``DataNormalizer``.
    """

    def __init__(
        self,
        config: CollectorManagerConfig,
        client_factory: ExchangeClientFactory,
        normalizers: dict[str, DataNormalizer],
    ) -> None:
        self._config = config
        self._client_factory = client_factory
        self._normalizers = normalizers
        self._scheduler = CollectorScheduler(config, client_factory, normalizers)

    # ── Lifecycle ───────────────────────────────────────────────

    async def start(self) -> None:
        """Start the collector subsystem.

        Creates all collectors and begins polling.
        Safe to call multiple times (idempotent after stop).
        """
        logger.info("CollectorManager starting...")
        await self._scheduler.start()
        logger.info("CollectorManager started")

    async def stop(self) -> None:
        """Stop the collector subsystem gracefully.

        Cancels all poll tasks and releases clients.
        Safe to call multiple times.
        """
        logger.info("CollectorManager stopping...")
        await self._scheduler.stop()
        logger.info("CollectorManager stopped")

    async def pause(self) -> None:
        """Pause all data collection."""
        await self._scheduler.pause()

    async def resume(self) -> None:
        """Resume all data collection."""
        await self._scheduler.resume()

    async def restart(self) -> None:
        """Restart all data collection."""
        await self._scheduler.restart()

    # ── Health ───────────────────────────────────────────────────

    @property
    def health(self) -> dict[str, Any]:
        """Aggregated health across all collectors."""
        return self._scheduler.get_health()

    @property
    def scheduler(self) -> CollectorScheduler:
        """The underlying scheduler instance."""
        return self._scheduler
