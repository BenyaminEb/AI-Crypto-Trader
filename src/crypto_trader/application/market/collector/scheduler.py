"""Collector scheduler.

Manages the lifecycle of multiple ``MarketDataCollector`` instances
for different exchanges and data types. Responsible for creating,
starting, stopping, and monitoring all collectors.
"""

from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.market.collector.collector import MarketDataCollector
from crypto_trader.application.market.collector.config import CollectorConfig, CollectorManagerConfig
from crypto_trader.application.market.collector.health import CollectorStatus
from crypto_trader.application.market.collector.normalizer import DataNormalizer
from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient
from crypto_trader.infrastructure.exchange.clients.registry import ExchangeClientFactory

logger = logging.getLogger("crypto_trader.collector.scheduler")

# Map data type strings to their default interval from config
_DATA_TYPE_INTERVAL_ATTR: dict[str, str] = {
    "ticker": "ticker_interval",
    "orderbook": "orderbook_interval",
    "trades": "trades_interval",
    "ohlcv": "ohlcv_interval",
    "funding_rate": "funding_interval",
    "open_interest": "open_interest_interval",
}


class CollectorScheduler:
    """Schedules and manages all ``MarketDataCollector`` instances.

    The scheduler is the entry point for the collector subsystem.
    It is created once and wired into the application's startup
    lifecycle (see ``lifespan.py``).

    Args:
        manager_config: Global collector configuration.
        client_factory: Factory for creating exchange clients.
        normalizers: Dictionary mapping exchange names to their
            ``DataNormalizer`` instances.
    """

    def __init__(
        self,
        manager_config: CollectorManagerConfig,
        client_factory: ExchangeClientFactory,
        normalizers: dict[str, DataNormalizer],
    ) -> None:
        self._config = manager_config
        self._client_factory = client_factory
        self._normalizers = normalizers
        self._collectors: dict[str, MarketDataCollector] = {}

    # ── Lifecycle ───────────────────────────────────────────────

    async def start(self) -> None:
        """Start all collectors.

        Creates a ``MarketDataCollector`` for every (exchange, data_type)
        combination and starts its polling loop.
        """
        logger.info("CollectorScheduler starting...")
        exchanges = self._resolve_exchanges()

        for exchange in exchanges:
            normalizer = self._normalizers.get(exchange)
            if normalizer is None:
                logger.warning("No normalizer registered for exchange '%s' — skipping", exchange)
                continue

            client = self._client_factory.create(exchange)

            for data_type in self._config.enabled_data_types:
                config = self._build_collector_config(data_type)
                if not config.symbols:
                    continue

                collector_key = f"{exchange}:{data_type}"
                collector = MarketDataCollector(
                    config=config,
                    client=client,
                    normalizer=normalizer,
                    exchange=exchange,
                )
                collector.start()
                self._collectors[collector_key] = collector
                logger.info(
                    "Started collector %s (%d symbols, %.1fs interval)",
                    collector_key, len(config.symbols), config.interval,
                )

        logger.info("CollectorScheduler started with %d collectors", len(self._collectors))

    async def stop(self) -> None:
        """Stop all collectors gracefully."""
        logger.info("CollectorScheduler stopping...")
        collectors = list(self._collectors.values())
        self._collectors.clear()
        for collector in collectors:
            await collector.stop()
        logger.info("CollectorScheduler stopped")

    async def pause(self) -> None:
        """Pause all collectors."""
        for collector in self._collectors.values():
            collector.pause()

    async def resume(self) -> None:
        """Resume all collectors."""
        for collector in self._collectors.values():
            collector.resume()

    async def restart(self) -> None:
        """Restart all collectors."""
        await self.stop()
        await self.start()

    # ── Health ───────────────────────────────────────────────────

    def get_health(self) -> dict[str, Any]:
        """Aggregated health of all collectors.

        Returns a dict keyed by collector key (``"exchange:data_type"``),
        with per-symbol health metrics inside.
        """
        result: dict[str, Any] = {}
        for key, collector in self._collectors.items():
            result[key] = {
                "status": self._aggregate_status(collector),
                "symbols": {
                    sym: {
                        "status": h.status.value,
                        "success_count": h.success_count,
                        "failure_count": h.failure_count,
                        "avg_latency": round(h.avg_latency, 3),
                        "uptime_ratio": round(h.uptime_ratio, 4),
                        "consecutive_failures": h.consecutive_failures,
                        "last_error": h.last_error,
                    }
                    for sym, h in collector.health.items()
                },
            }
        return result

    def get_collector(self, key: str) -> MarketDataCollector | None:
        """Get a collector by key (``"exchange:data_type"``)."""
        return self._collectors.get(key)

    # ── Internal ─────────────────────────────────────────────────

    def _resolve_exchanges(self) -> list[str]:
        """Determine which exchanges to collect from."""
        if self._config.enabled_exchanges:
            return list(self._config.enabled_exchanges)
        return self._client_factory.list_available()

    def _build_collector_config(self, data_type: str) -> CollectorConfig:
        """Build a ``CollectorConfig`` for a data type."""
        interval_attr = _DATA_TYPE_INTERVAL_ATTR.get(data_type, "ticker_interval")
        interval = getattr(self._config, interval_attr, 1.0)
        return CollectorConfig(
            data_type=data_type,
            interval=float(interval),
            symbols=self._config.enabled_symbols,
            max_retries=self._config.max_retries,
        )

    @staticmethod
    def _aggregate_status(collector: MarketDataCollector) -> str:
        """Derive an aggregate status from per-symbol health."""
        statuses = {h.status for h in collector.health.values()}
        if CollectorStatus.ERROR in statuses:
            return "degraded"
        if CollectorStatus.PAUSED in statuses:
            return "paused"
        if CollectorStatus.RUNNING in statuses:
            return "running"
        return "stopped"
