"""Market Data Collector.

A ``MarketDataCollector`` manages the polling loop for one data type
(ticker, orderbook, etc.) across one exchange.

It creates one ``CollectorWorker`` per symbol and schedules periodic
polling via an asyncio task.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from crypto_trader.application.market.collector.config import CollectorConfig
from crypto_trader.application.market.collector.health import CollectorHealth
from crypto_trader.application.market.collector.normalizer import DataNormalizer
from crypto_trader.application.market.collector.worker import CollectorWorker
from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient

logger = logging.getLogger("crypto_trader.collector")


class MarketDataCollector:
    """Manages periodic polling for one (exchange, data type) combination.

    Args:
        config: Collector configuration.
        client: Exchange client for API calls.
        normalizer: Normalizer for payload conversion.
        exchange: Exchange name.
    """

    def __init__(
        self,
        config: CollectorConfig,
        client: BaseExchangeClient,
        normalizer: DataNormalizer,
        exchange: str,
    ) -> None:
        self._config = config
        self._client = client
        self._normalizer = normalizer
        self._exchange = exchange
        self._workers: dict[str, CollectorWorker] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._health_registry: dict[str, CollectorHealth] = {}
        self._stop_event = asyncio.Event()
        self._paused = False

    # ── Lifecycle ───────────────────────────────────────────────

    def start(self) -> None:
        """Start the collector (creates poll tasks for each symbol)."""
        self._stop_event.clear()
        self._paused = False

        for symbol in self._config.symbols:
            if symbol in self._tasks:
                continue

            health = CollectorHealth(
                data_type=self._config.data_type,
                exchange=self._exchange,
                symbol=symbol,
                interval=self._config.interval,
            )
            worker = CollectorWorker(
                data_type=self._config.data_type,
                client=self._client,
                normalizer=self._normalizer,
                health=health,
                max_retries=self._config.max_retries,
                retry_delay=self._config.retry_delay,
            )
            self._workers[symbol] = worker
            self._health_registry[symbol] = health
            task = asyncio.create_task(self._poll_loop(symbol))
            self._tasks[symbol] = task
            logger.info(
                "[%s] Started %s collector for %s (interval=%.1fs)",
                self._exchange, self._config.data_type, symbol, self._config.interval,
            )

    async def stop(self) -> None:
        """Stop the collector and cancel all poll tasks."""
        self._stop_event.set()
        tasks = list(self._tasks.values())
        self._tasks.clear()
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        for health in self._health_registry.values():
            health.status = type(health.status).STOPPED  # type: ignore[attr-defined]
        logger.info(
            "[%s] Stopped %s collector",
            self._exchange, self._config.data_type,
        )

    def pause(self) -> None:
        """Pause polling (in-flight polls complete, no new polls start)."""
        self._paused = True
        for health in self._health_registry.values():
            health.status = type(health.status).PAUSED  # type: ignore[attr-defined]
        logger.info(
            "[%s] Paused %s collector",
            self._exchange, self._config.data_type,
        )

    def resume(self) -> None:
        """Resume polling after a pause."""
        self._paused = False
        self._stop_event.clear()
        for health in self._health_registry.values():
            health.status = type(health.status).RUNNING  # type: ignore[attr-defined]
        logger.info(
            "[%s] Resumed %s collector",
            self._exchange, self._config.data_type,
        )

    async def restart(self) -> None:
        """Restart the collector (stop then start)."""
        await self.stop()
        self.start()

    @property
    def is_running(self) -> bool:
        return bool(self._tasks) and not self._stop_event.is_set()

    # ── Health ───────────────────────────────────────────────────

    @property
    def health(self) -> dict[str, CollectorHealth]:
        """Health metrics keyed by symbol."""
        return dict(self._health_registry)

    def get_health(self, symbol: str) -> CollectorHealth | None:
        """Health metrics for a specific symbol."""
        return self._health_registry.get(symbol)

    # ── Poll loop ────────────────────────────────────────────────

    async def _poll_loop(self, symbol: str) -> None:
        """Infinite polling loop for a single symbol.

        Polls at the configured interval until ``stop()`` is called.
        """
        worker = self._workers.get(symbol)
        if worker is None:
            return

        while not self._stop_event.is_set():
            if self._paused:
                await asyncio.sleep(0.1)
                continue

            await self._poll_symbol(symbol, worker)
            await asyncio.sleep(self._config.interval)

    async def _poll_symbol(self, symbol: str, worker: CollectorWorker) -> None:
        """Poll one symbol and route to the correct worker method."""
        try:
            data_type = self._config.data_type
            if data_type == "ticker":
                await worker.poll_ticker(symbol)
            elif data_type == "orderbook":
                await worker.poll_orderbook(symbol)
            elif data_type == "trades":
                await worker.poll_trades(symbol)
            elif data_type == "ohlcv":
                await worker.poll_ohlcv(symbol)
            elif data_type == "funding_rate":
                await worker.poll_funding_rate(symbol)
            elif data_type == "open_interest":
                await worker.poll_open_interest(symbol)
        except Exception:
            logger.exception(
                "[%s] Unexpected error polling %s %s",
                self._exchange, self._config.data_type, symbol,
            )
