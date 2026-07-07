"""PersistenceWorker — subscribes to EventBus events and persists data.

Receives canonical market events and writes to both Redis (cache)
and PostgreSQL (historical storage).

Failure isolation:
- Redis failure → continue PG writes, log error
- PG failure → continue Redis writes, log error
- Never crash, never stop the Event Bus
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from datetime import datetime, timezone
from typing import Any

from crypto_trader.infrastructure.message_bus.bus import EventBus
from crypto_trader.infrastructure.message_bus.events import (
    BusEvent,
    FundingRateUpdated,
    Heartbeat,
    LiquidationReceived,
    OHLCVUpdated,
    OpenInterestUpdated,
    OrderBookUpdated,
    TickerUpdated,
    TradeReceived,
)
from crypto_trader.infrastructure.persistence.persistence_health import (
    PersistenceHealth,
)
from crypto_trader.infrastructure.persistence.postgres_repository import (
    PostgresRepository,
)
from crypto_trader.infrastructure.persistence.redis_repository import (
    RedisRepository,
)

logger = logging.getLogger("crypto_trader.persistence")

# Number of rows to accumulate before flushing to PG
BATCH_FLUSH_SIZE = 100
BATCH_FLUSH_INTERVAL = 5.0  # seconds


class PersistenceWorker:
    """Subscribes to Event Bus events and persists them.

    Accumulates historical data in batches for efficient PG inserts
    while writing latest values to Redis immediately.
    """

    def __init__(
        self,
        bus: EventBus,
        redis_repo: RedisRepository,
        postgres_repo: PostgresRepository,
        health: PersistenceHealth,
        batch_flush_size: int = BATCH_FLUSH_SIZE,
        batch_flush_interval: float = BATCH_FLUSH_INTERVAL,
    ) -> None:
        self._bus = bus
        self._redis = redis_repo
        self._postgres = postgres_repo
        self._health = health
        self._batch_flush_size = batch_flush_size
        self._batch_flush_interval = batch_flush_interval

        # Batch buffers for PG
        self._ohlcv_buffer: list[dict[str, Any]] = []
        self._trades_buffer: list[dict[str, Any]] = []
        self._funding_buffer: list[dict[str, Any]] = []
        self._open_interest_buffer: list[dict[str, Any]] = []
        self._liquidation_buffer: list[dict[str, Any]] = []

        self._flush_task: asyncio.Task[None] | None = None
        self._unsubscribe_callbacks: list[Callable[[], None]] = []

    async def start(self) -> None:
        """Subscribe to all market event topics and start flush loop."""
        self._unsubscribe_callbacks = [
            await self._bus.subscribe("TickerUpdated.**", self._on_ticker),
            await self._bus.subscribe("OHLCVUpdated.**", self._on_ohlcv),
            await self._bus.subscribe("TradeReceived.**", self._on_trade),
            await self._bus.subscribe("OrderBookUpdated.**", self._on_orderbook),
            await self._bus.subscribe("FundingRateUpdated.**", self._on_funding),
            await self._bus.subscribe("OpenInterestUpdated.**", self._on_open_interest),
            await self._bus.subscribe("LiquidationReceived.**", self._on_liquidation),
            await self._bus.subscribe("Heartbeat.**", self._on_heartbeat),
        ]
        self._flush_task = asyncio.create_task(
            self._periodic_flush(),
            name="persistence-flush",
        )
        self._health.worker_active = True
        logger.info(
            "Persistence worker started, subscribed to %d topics",
            len(self._unsubscribe_callbacks),
        )

    async def stop(self) -> None:
        """Unsubscribe from events and flush remaining batches."""
        for unsub in self._unsubscribe_callbacks:
            try:
                unsub()
            except Exception:
                pass
        self._unsubscribe_callbacks.clear()

        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
            self._flush_task = None

        await self._flush_all()
        self._health.worker_active = False
        logger.info("Persistence worker stopped")

    # ── Event handlers ───────────────────────────────────────────

    async def _on_ticker(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        await self._redis.set_ticker(
            event.exchange,
            event.symbol,
            {
                "exchange": event.exchange,
                "symbol": event.symbol,
                "bid": payload.get("bid"),
                "ask": payload.get("ask"),
                "last": payload.get("last"),
                "volume": payload.get("volume"),
                "high_24h": payload.get("high_24h"),
                "low_24h": payload.get("low_24h"),
                "timestamp": event.timestamp.isoformat(),
            },
        )
        self._health.record_redis_success()

    async def _on_ohlcv(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        self._ohlcv_buffer.append({
            "exchange": event.exchange,
            "symbol": event.symbol,
            "interval": payload.get("interval"),
            "open_time": payload.get("open_time"),
            "close_time": payload.get("close_time"),
            "open": payload.get("open"),
            "high": payload.get("high"),
            "low": payload.get("low"),
            "close": payload.get("close"),
            "volume": payload.get("volume"),
            "trade_count": payload.get("trade_count"),
        })
        if len(self._ohlcv_buffer) >= self._batch_flush_size:
            await self._flush_ohlcv()

    async def _on_trade(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        self._trades_buffer.append({
            "exchange": event.exchange,
            "symbol": event.symbol,
            "trade_id": payload.get("trade_id"),
            "side": payload.get("side"),
            "price": payload.get("price"),
            "quantity": payload.get("quantity"),
            "trade_time": payload.get("trade_time", event.timestamp.isoformat()),
            "is_buyer_maker": payload.get("is_buyer_maker", False),
        })
        if len(self._trades_buffer) >= self._batch_flush_size:
            await self._flush_trades()

    async def _on_orderbook(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        await self._redis.set_orderbook(
            event.exchange,
            event.symbol,
            {
                "exchange": event.exchange,
                "symbol": event.symbol,
                "bids": payload.get("bids"),
                "asks": payload.get("asks"),
                "timestamp": event.timestamp.isoformat(),
            },
        )
        self._health.record_redis_success()

    async def _on_funding(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        await self._redis.set_funding_rate(
            event.exchange,
            event.symbol,
            {
                "exchange": event.exchange,
                "symbol": event.symbol,
                "funding_rate": payload.get("funding_rate"),
                "funding_time": payload.get("funding_time"),
                "mark_price": payload.get("mark_price"),
            },
        )
        self._health.record_redis_success()
        self._funding_buffer.append({
            "exchange": event.exchange,
            "symbol": event.symbol,
            "funding_rate": payload.get("funding_rate"),
            "funding_time": payload.get("funding_time"),
            "mark_price": payload.get("mark_price"),
        })
        if len(self._funding_buffer) >= self._batch_flush_size:
            await self._flush_funding()

    async def _on_open_interest(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        await self._redis.set_open_interest(
            event.exchange,
            event.symbol,
            {
                "exchange": event.exchange,
                "symbol": event.symbol,
                "open_interest": payload.get("open_interest"),
                "value": payload.get("value"),
                "timestamp": event.timestamp.isoformat(),
            },
        )
        self._health.record_redis_success()
        self._open_interest_buffer.append({
            "exchange": event.exchange,
            "symbol": event.symbol,
            "open_interest": payload.get("open_interest"),
            "value": payload.get("value"),
            "timestamp": event.timestamp.isoformat(),
        })
        if len(self._open_interest_buffer) >= self._batch_flush_size:
            await self._flush_open_interest()

    async def _on_liquidation(self, event: BusEvent) -> None:
        self._health.record_event_received()
        payload = event.payload
        await self._redis.set_liquidation(
            event.exchange,
            event.symbol,
            {
                "exchange": event.exchange,
                "symbol": event.symbol,
                "side": payload.get("side"),
                "price": payload.get("price"),
                "quantity": payload.get("quantity"),
                "position_side": payload.get("position_side"),
                "timestamp": event.timestamp.isoformat(),
            },
        )
        self._health.record_redis_success()
        self._liquidation_buffer.append({
            "exchange": event.exchange,
            "symbol": event.symbol,
            "side": payload.get("side"),
            "price": payload.get("price"),
            "quantity": payload.get("quantity"),
            "position_side": payload.get("position_side"),
            "timestamp": event.timestamp.isoformat(),
        })
        if len(self._liquidation_buffer) >= self._batch_flush_size:
            await self._flush_liquidation()

    async def _on_heartbeat(self, event: BusEvent) -> None:
        self._health.record_event_received()

    # ── Batch flush methods ──────────────────────────────────────

    async def _flush_ohlcv(self) -> None:
        if not self._ohlcv_buffer:
            return
        rows = list(self._ohlcv_buffer)
        self._ohlcv_buffer.clear()
        count = await self._postgres.insert_ohlcv(rows)
        if count:
            self._health.record_postgres_success()
        else:
            self._health.record_postgres_failure()

    async def _flush_trades(self) -> None:
        if not self._trades_buffer:
            return
        rows = list(self._trades_buffer)
        self._trades_buffer.clear()
        count = await self._postgres.insert_trades(rows)
        if count:
            self._health.record_postgres_success()
        else:
            self._health.record_postgres_failure()

    async def _flush_funding(self) -> None:
        if not self._funding_buffer:
            return
        rows = list(self._funding_buffer)
        self._funding_buffer.clear()
        count = await self._postgres.insert_funding_history(rows)
        if count:
            self._health.record_postgres_success()
        else:
            self._health.record_postgres_failure()

    async def _flush_open_interest(self) -> None:
        if not self._open_interest_buffer:
            return
        rows = list(self._open_interest_buffer)
        self._open_interest_buffer.clear()
        count = await self._postgres.insert_open_interest_history(rows)
        if count:
            self._health.record_postgres_success()
        else:
            self._health.record_postgres_failure()

    async def _flush_liquidation(self) -> None:
        if not self._liquidation_buffer:
            return
        rows = list(self._liquidation_buffer)
        self._liquidation_buffer.clear()
        count = await self._postgres.insert_liquidation_history(rows)
        if count:
            self._health.record_postgres_success()
        else:
            self._health.record_postgres_failure()

    async def _flush_all(self) -> None:
        """Flush all pending batches."""
        await self._flush_ohlcv()
        await self._flush_trades()
        await self._flush_funding()
        await self._flush_open_interest()
        await self._flush_liquidation()

    async def _periodic_flush(self) -> None:
        """Periodically flush batched data to PostgreSQL."""
        try:
            while True:
                await asyncio.sleep(self._batch_flush_interval)
                await self._flush_all()
        except asyncio.CancelledError:
            pass
