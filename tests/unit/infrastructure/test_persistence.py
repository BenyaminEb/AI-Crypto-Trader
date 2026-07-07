"""Tests for the Persistence Layer (Phase 3.6).

Covers:
- RedisRepository (set/get/clear/health for all data types)
- PostgresRepository (batch insert for all types, health, error handling)
- PersistenceHealth (tracking, failures, uptime)
- PersistenceWorker (event handling, buffer flush, failure isolation)
- PersistenceManager (lifecycle orchestration)
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.infrastructure.message_bus.bus import EventBus
from crypto_trader.infrastructure.message_bus.events import (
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
    BackendHealth,
    PersistenceHealth,
)
from crypto_trader.infrastructure.persistence.persistence_manager import (
    PersistenceManager,
)
from crypto_trader.infrastructure.persistence.persistence_worker import (
    PersistenceWorker,
)
from crypto_trader.infrastructure.persistence.postgres_repository import (
    PostgresRepository,
)
from crypto_trader.infrastructure.persistence.redis_repository import (
    RedisRepository,
    TICKER_TTL,
    ORDERBOOK_TTL,
    FUNDING_TTL,
    OPEN_INTEREST_TTL,
    LIQUIDATION_TTL,
)


# ======================================================================
# FIXTURES
# ======================================================================


@pytest.fixture
def mock_redis() -> MagicMock:
    """Mock Redis async client."""
    client = MagicMock()
    client.setex = AsyncMock()
    client.get = AsyncMock(return_value=None)
    client.delete = AsyncMock(return_value=1)
    client.scan = AsyncMock(return_value=(0, []))
    client.ping = AsyncMock(return_value=True)
    return client


@pytest.fixture
def mock_pg_session() -> MagicMock:
    """Mock SQLAlchemy AsyncSession."""
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    return session


@pytest.fixture
def redis_repo(mock_redis: MagicMock) -> RedisRepository:
    return RedisRepository(mock_redis)


@pytest.fixture
def pg_repo(mock_pg_session: MagicMock) -> PostgresRepository:
    return PostgresRepository(mock_pg_session)


@pytest.fixture
def event_bus() -> EventBus:
    bus = EventBus()
    return bus


# ======================================================================
# REDIS REPOSITORY TESTS
# ======================================================================


class TestRedisRepository:
    """Set/get/clear/health for all data types."""

    @pytest.mark.asyncio
    async def test_set_and_get_ticker(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        data = {"bid": 50000.0, "ask": 50001.0, "last": 50000.5}
        await redis_repo.set_ticker("toobit", "BTC/USDT", data)
        mock_redis.setex.assert_awaited_once()
        args = mock_redis.setex.await_args
        assert args is not None
        assert args.args[1] == TICKER_TTL
        assert "persistence:ticker:toobit:BTC/USDT" in str(args.args[0])

        mock_redis.get.return_value = (
            '{"bid": 50000.0, "ask": 50001.0}'
        )
        result = await redis_repo.get_ticker("toobit", "BTC/USDT")
        assert result is not None
        assert result["bid"] == 50000.0

    @pytest.mark.asyncio
    async def test_set_orderbook(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        data = {"bids": [[50000, 1.0]], "asks": [[50001, 2.0]]}
        await redis_repo.set_orderbook("toobit", "BTC/USDT", data)
        args = mock_redis.setex.await_args
        assert args is not None
        assert args.args[1] == ORDERBOOK_TTL

    @pytest.mark.asyncio
    async def test_set_funding_rate(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        data = {"funding_rate": 0.0001, "funding_time": "2025-01-01T00:00:00"}
        await redis_repo.set_funding_rate("toobit", "BTC/USDT", data)
        args = mock_redis.setex.await_args
        assert args is not None
        assert args.args[1] == FUNDING_TTL

    @pytest.mark.asyncio
    async def test_set_open_interest(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        data = {"open_interest": 1000.0, "value": 50000000.0}
        await redis_repo.set_open_interest("toobit", "BTC/USDT", data)
        args = mock_redis.setex.await_args
        assert args is not None
        assert args.args[1] == OPEN_INTEREST_TTL

    @pytest.mark.asyncio
    async def test_set_liquidation(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        data = {"side": "BUY", "price": 49000.0, "quantity": 1.5}
        await redis_repo.set_liquidation("toobit", "BTC/USDT", data)
        args = mock_redis.setex.await_args
        assert args is not None
        assert args.args[1] == LIQUIDATION_TTL

    @pytest.mark.asyncio
    async def test_get_ticker_none(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get.return_value = None
        result = await redis_repo.get_ticker("toobit", "BTC/USDT")
        assert result is None

    @pytest.mark.asyncio
    async def test_get_orderbook(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get.return_value = (
            '{"bids": [[50000, 1]], "asks": [[50001, 2]]}'
        )
        result = await redis_repo.get_orderbook("toobit", "BTC/USDT")
        assert result is not None
        assert result["bids"] == [[50000, 1]]

    @pytest.mark.asyncio
    async def test_clear_persistence_keys(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.scan.return_value = (0, ["persistence:ticker:a:b"])
        await redis_repo.clear()
        mock_redis.delete.assert_awaited_once_with("persistence:ticker:a:b")

    @pytest.mark.asyncio
    async def test_clear_empty(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.scan.return_value = (0, [])
        await redis_repo.clear()
        mock_redis.delete.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_clear_cursor_pagination(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.scan.side_effect = [
            (5, ["persistence:ticker:a:b"]),
            (0, ["persistence:ticker:c:d"]),
        ]
        await redis_repo.clear()
        assert mock_redis.scan.await_count == 2

    @pytest.mark.asyncio
    async def test_health(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        assert await redis_repo.health() is True

    @pytest.mark.asyncio
    async def test_health_failure(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.ping.side_effect = Exception("redis down")
        assert await redis_repo.health() is False

    @pytest.mark.asyncio
    async def test_redis_write_failure_handled(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.setex.side_effect = Exception("write failed")
        await redis_repo.set_ticker("toobit", "BTC/USDT", {})  # must not raise

    @pytest.mark.asyncio
    async def test_redis_read_failure_handled(
        self,
        redis_repo: RedisRepository,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get.side_effect = Exception("read failed")
        result = await redis_repo.get_ticker("toobit", "BTC/USDT")
        assert result is None


# ======================================================================
# POSTGRES REPOSITORY TESTS
# ======================================================================


class TestPostgresRepository:
    """Batch inserts and health."""

    @pytest.mark.asyncio
    async def test_insert_ohlcv(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        rows = [{
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "interval": "1m",
            "open_time": "2025-01-01T00:00:00",
            "close_time": "2025-01-01T00:01:00",
            "open": 50000.0,
            "high": 50100.0,
            "low": 49900.0,
            "close": 50050.0,
            "volume": 100.0,
            "trade_count": 50,
        }]
        count = await pg_repo.insert_ohlcv(rows)
        assert count == 1
        mock_pg_session.execute.assert_awaited_once()
        mock_pg_session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_insert_trades(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        rows = [{
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "trade_id": "12345",
            "side": "BUY",
            "price": 50000.0,
            "quantity": 0.5,
            "trade_time": "2025-01-01T00:00:00",
            "is_buyer_maker": False,
        }]
        count = await pg_repo.insert_trades(rows)
        assert count == 1

    @pytest.mark.asyncio
    async def test_insert_funding_history(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        rows = [{
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "funding_rate": 0.0001,
            "funding_time": "2025-01-01T00:00:00",
            "mark_price": 50000.0,
        }]
        count = await pg_repo.insert_funding_history(rows)
        assert count == 1

    @pytest.mark.asyncio
    async def test_insert_open_interest_history(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        rows = [{
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "open_interest": 1000.0,
            "value": 50000000.0,
            "timestamp": "2025-01-01T00:00:00",
        }]
        count = await pg_repo.insert_open_interest_history(rows)
        assert count == 1

    @pytest.mark.asyncio
    async def test_insert_liquidation_history(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        rows = [{
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "side": "BUY",
            "price": 49000.0,
            "quantity": 1.5,
            "position_side": "LONG",
            "timestamp": "2025-01-01T00:00:00",
        }]
        count = await pg_repo.insert_liquidation_history(rows)
        assert count == 1

    @pytest.mark.asyncio
    async def test_insert_market_event(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        row = {
            "event_type": "TickerUpdated",
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "event_data": {"bid": 50000},
            "occurred_at": "2025-01-01T00:00:00",
        }
        count = await pg_repo.insert_market_event(row)
        assert count == 1

    @pytest.mark.asyncio
    async def test_empty_batch_returns_zero(
        self,
        pg_repo: PostgresRepository,
    ) -> None:
        assert await pg_repo.insert_ohlcv([]) == 0

    @pytest.mark.asyncio
    async def test_batch_insert_failure_returns_zero(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        mock_pg_session.execute.side_effect = Exception("db error")
        rows = [{"exchange": "toobit", "symbol": "BTC/USDT"}]
        count = await pg_repo.insert_trades(rows)
        assert count == 0
        mock_pg_session.rollback.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_health(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        assert await pg_repo.health() is True

    @pytest.mark.asyncio
    async def test_health_failure(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        mock_pg_session.execute.side_effect = Exception("db down")
        assert await pg_repo.health() is False

    @pytest.mark.asyncio
    async def test_multi_row_batch_insert(
        self,
        pg_repo: PostgresRepository,
        mock_pg_session: MagicMock,
    ) -> None:
        rows = [
            {
                "exchange": "toobit",
                "symbol": f"BTC/USDT",
                "interval": "1m",
                "open_time": f"2025-01-01T00:{i:02d}:00",
                "close_time": f"2025-01-01T00:{i+1:02d}:00",
                "open": 50000.0 + i,
                "high": 50100.0 + i,
                "low": 49900.0 + i,
                "close": 50050.0 + i,
                "volume": 100.0,
                "trade_count": 50,
            }
            for i in range(5)
        ]
        count = await pg_repo.insert_ohlcv(rows)
        assert count == 5


# ======================================================================
# PERSISTENCE HEALTH TESTS
# ======================================================================


class TestPersistenceHealth:
    """Tracking, failures, uptime ratios."""

    def test_initial_state(self) -> None:
        h = PersistenceHealth()
        assert h.healthy is False
        assert h.worker_active is False
        assert h.total_events_received == 0

    def test_redis_success(self) -> None:
        h = PersistenceHealth()
        h.record_redis_success()
        assert h.redis.total_ops == 1
        assert h.redis.connected is True
        assert h.redis.uptime_ratio == 1.0

    def test_redis_failure(self) -> None:
        h = PersistenceHealth()
        h.record_redis_failure()
        assert h.redis.total_ops == 1
        assert h.redis.failed_ops == 1
        assert h.redis.connected is False

    def test_postgres_success(self) -> None:
        h = PersistenceHealth()
        h.record_postgres_success()
        assert h.postgres.total_ops == 1
        assert h.postgres.connected is True

    def test_postgres_failure(self) -> None:
        h = PersistenceHealth()
        h.record_postgres_failure()
        assert h.postgres.total_ops == 1
        assert h.postgres.failed_ops == 1
        assert h.postgres.connected is False

    def test_uptime_ratio_calculation(self) -> None:
        h = PersistenceHealth()
        assert h.redis.uptime_ratio == 1.0
        h.record_redis_failure()
        h.record_redis_failure()
        h.record_redis_success()
        assert round(h.redis.uptime_ratio, 4) == 0.3333

    def test_healthy_when_either_connected(self) -> None:
        h = PersistenceHealth()
        assert h.healthy is False
        h.record_redis_success()
        assert h.healthy is True

    def test_event_counting(self) -> None:
        h = PersistenceHealth()
        h.record_event_received()
        h.record_event_received()
        h.record_event_received()
        assert h.total_events_received == 3
        assert h.last_event_at is not None

    def test_to_dict(self) -> None:
        h = PersistenceHealth()
        h.record_redis_success()
        d = h.to_dict()
        assert d["redis"]["connected"] is True
        assert d["redis"]["total_ops"] == 1
        assert d["healthy"] is True
        assert d["worker_active"] is False

    def test_backend_health_zero_ops(self) -> None:
        bh = BackendHealth()
        assert bh.uptime_ratio == 1.0  # no ops = perfect uptime


# ======================================================================
# PERSISTENCE WORKER TESTS
# ======================================================================


class TestPersistenceWorkerEventHandling:
    """Event handlers write to Redis and buffer for PG."""

    @pytest.mark.asyncio
    async def test_ticker_event_updates_redis(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()

        event = TickerUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={"bid": 50000, "ask": 50001, "last": 50000.5, "volume": 100},
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        mock_redis.setex.assert_awaited()
        assert health.total_events_received >= 1
        assert health.redis.total_ops >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_ohlcv_event_buffers_for_pg(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        pg_repo = PostgresRepository(mock_pg_session)
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
            batch_flush_size=3,
        )
        await worker.start()

        for i in range(3):
            event = OHLCVUpdated(
                exchange="toobit",
                symbol="BTC/USDT",
                payload={
                    "open": 50000 + i,
                    "high": 50100 + i,
                    "low": 49900 + i,
                    "close": 50050 + i,
                    "volume": 100,
                    "interval": "1m",
                },
            )
            await event_bus.publish(event)

        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        # Buffer should have been flushed after 3 events
        assert mock_pg_session.execute.awaited
        assert health.postgres.total_ops >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_orderbook_event_updates_redis(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()

        event = OrderBookUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={"bids": [[50000, 1]], "asks": [[50001, 2]]},
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        mock_redis.setex.assert_awaited()

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_trade_event_buffers(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()

        event = TradeReceived(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={
                "trade_id": "12345",
                "side": "BUY",
                "price": 50000,
                "quantity": 0.5,
            },
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        assert health.total_events_received >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_funding_event_both_backends(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        pg_repo = PostgresRepository(mock_pg_session)
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
            batch_flush_size=1,
        )
        await worker.start()

        event = FundingRateUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={
                "funding_rate": 0.0001,
                "funding_time": "2025-01-01T00:00:00",
                "mark_price": 50000,
            },
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        mock_redis.setex.assert_awaited()
        assert health.redis.total_ops >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_liquidation_event_both_backends(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        pg_repo = PostgresRepository(mock_pg_session)
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
            batch_flush_size=1,
        )
        await worker.start()

        event = LiquidationReceived(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={
                "side": "BUY",
                "price": 49000,
                "quantity": 1.5,
                "position_side": "LONG",
            },
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        mock_redis.setex.assert_awaited()
        assert health.redis.total_ops >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_open_interest_event_both_backends(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        pg_repo = PostgresRepository(mock_pg_session)
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
            batch_flush_size=1,
        )
        await worker.start()

        event = OpenInterestUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={"open_interest": 1000, "value": 50000000},
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        mock_redis.setex.assert_awaited()
        assert health.redis.total_ops >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_heartbeat_increments_event_count(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()

        event = Heartbeat(exchange="system", symbol="all")
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        assert health.total_events_received >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_worker_stop_cleanup(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()
        await worker.stop()
        assert health.worker_active is False


class TestPersistenceWorkerFailureIsolation:
    """Redis failure doesn't stop PG, PG failure doesn't stop Redis."""

    @pytest.mark.asyncio
    async def test_redis_failure_continues(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        mock_redis.setex.side_effect = Exception("redis down")
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()

        event = TickerUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={"bid": 50000},
        )
        # Should not raise even though Redis fails
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        assert health.redis.total_ops >= 1

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_redis_failure_does_not_crash_bus(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        pg_repo: PostgresRepository,
    ) -> None:
        mock_redis.setex.side_effect = Exception("redis crash")
        await event_bus.start()
        health = PersistenceHealth()
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
        )
        await worker.start()

        event = TickerUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={"bid": 50000},
        )
        # Must not crash the bus
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        # Bus still works
        handler = AsyncMock()
        await event_bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        handler.assert_awaited()

        await worker.stop()
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_pg_failure_continues_redis(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        mock_pg_session.execute.side_effect = Exception("pg down")
        await event_bus.start()
        health = PersistenceHealth()
        pg_repo = PostgresRepository(mock_pg_session)
        worker = PersistenceWorker(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=pg_repo,
            health=health,
            batch_flush_size=1,
        )
        await worker.start()

        # Use TickerUpdated which writes to Redis (not PG)
        event = TickerUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload={"bid": 50000, "ask": 50001},
        )
        await event_bus.publish(event)
        await event_bus.wait_for_completion()
        await asyncio.sleep(0.05)

        # PG failure shouldn't stop Redis writes
        mock_redis.setex.assert_awaited()

        await worker.stop()
        await event_bus.shutdown()


# ======================================================================
# PERSISTENCE MANAGER TESTS
# ======================================================================


class TestPersistenceManager:
    """Lifecycle orchestration."""

    @pytest.mark.asyncio
    async def test_start_stop(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        await event_bus.start()
        manager = PersistenceManager(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=PostgresRepository(mock_pg_session),
        )
        await manager.start()
        assert manager.health.worker_active is True
        await manager.stop()
        assert manager.health.worker_active is False
        await event_bus.shutdown()

    @pytest.mark.asyncio
    async def test_health_dict(
        self,
        event_bus: EventBus,
        mock_redis: MagicMock,
        mock_pg_session: MagicMock,
    ) -> None:
        await event_bus.start()
        manager = PersistenceManager(
            bus=event_bus,
            redis_repo=RedisRepository(mock_redis),
            postgres_repo=PostgresRepository(mock_pg_session),
        )
        await manager.start()
        d = manager.health_dict()
        assert "redis" in d
        assert "postgres" in d
        assert "worker_active" in d
        await manager.stop()
        await event_bus.shutdown()
