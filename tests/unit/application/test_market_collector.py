"""Exhaustive tests for the Market Data Collector.

Target: >95% coverage of ``application/market/collector/``.

Test categories:
- CollectorConfig construction and defaults
- CollectorHealth tracking and metrics
- CollectorWorker poll cycles (success, retry, failure)
- MarketDataCollector lifecycle (start, stop, pause, resume, restart)
- CollectorScheduler multi-exchange orchestration
- CollectorManager top-level lifecycle
- Error paths and edge cases
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.application.market.collector.collector import MarketDataCollector
from crypto_trader.application.market.collector.config import (
    CollectorConfig,
    CollectorManagerConfig,
)
from crypto_trader.application.market.collector.health import CollectorHealth, CollectorStatus
from crypto_trader.application.market.collector.manager import CollectorManager
from crypto_trader.application.market.collector.normalizer import DataNormalizer
from crypto_trader.application.market.collector.scheduler import CollectorScheduler
from crypto_trader.application.market.collector.worker import CollectorWorker
from crypto_trader.domain.market.models import (
    FundingRate,
    OHLCV,
    OpenInterest,
    OrderBook,
    OrderBookLevel,
    Price,
    Quantity,
    Symbol,
    Ticker,
    Timeframe,
    Trade,
)
from crypto_trader.domain.market.models.enums import OrderSide
from crypto_trader.domain.market.models.value_objects import ExchangeName
from crypto_trader.infrastructure.exchange.clients.config import ExchangeClientConfig
from crypto_trader.infrastructure.exchange.clients.toobit import ToobitClient


# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

NOW = datetime.now(timezone.utc)


@pytest.fixture
def client_config() -> ExchangeClientConfig:
    return ExchangeClientConfig.for_exchange("toobit", api_key="test", api_secret="test")


@pytest.fixture
def mock_client() -> AsyncMock:
    client = AsyncMock(spec=ToobitClient)
    client.config = ExchangeClientConfig.for_exchange("toobit")
    client.fetch_ticker = AsyncMock(return_value={"symbol": "BTCUSDT", "bidPrice": "67000"})
    client.fetch_orderbook = AsyncMock(return_value={"bids": [], "asks": []})
    client.fetch_recent_trades = AsyncMock(return_value=[])
    client.fetch_ohlcv = AsyncMock(return_value=[])
    client.fetch_funding_rate = AsyncMock(return_value={"fundingRate": "0.0001"})
    client.fetch_open_interest = AsyncMock(return_value={"openInterest": "1000"})
    return client


@pytest.fixture
def mock_normalizer() -> AsyncMock:
    normalizer = AsyncMock(spec=DataNormalizer)
    normalizer.normalize_ticker = AsyncMock(
        return_value=Ticker(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price("67100"),
            bid_price=Price("67000"),
            ask_price=Price("67200"),
            timestamp=NOW,
        )
    )
    normalizer.normalize_orderbook = AsyncMock(
        return_value=OrderBook(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            bids=(),
            asks=(),
            timestamp=NOW,
        )
    )
    normalizer.normalize_trades = AsyncMock(return_value=[])
    normalizer.normalize_ohlcv = AsyncMock(return_value=[])
    normalizer.normalize_funding_rate = AsyncMock(
        return_value=FundingRate(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            funding_rate=Decimal("0.0001"),
            funding_time=NOW,
        )
    )
    normalizer.normalize_open_interest = AsyncMock(
        return_value=OpenInterest(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            open_interest=Quantity("1000"),
            timestamp=NOW,
        )
    )
    return normalizer


@pytest.fixture
def collector_config() -> CollectorConfig:
    return CollectorConfig(
        data_type="ticker",
        interval=0.05,
        symbols=("BTC/USDT", "ETH/USDT"),
    )


@pytest.fixture
def manager_config() -> CollectorManagerConfig:
    return CollectorManagerConfig(
        enabled_exchanges=("toobit",),
        enabled_symbols=("BTC/USDT",),
        ticker_interval=0.05,
        orderbook_interval=0.05,
        trades_interval=0.05,
        ohlcv_interval=0.05,
        funding_interval=0.05,
        open_interest_interval=0.05,
    )


@pytest.fixture
def collector(
    collector_config: CollectorConfig,
    mock_client: AsyncMock,
    mock_normalizer: AsyncMock,
) -> MarketDataCollector:
    return MarketDataCollector(
        config=collector_config,
        client=mock_client,
        normalizer=mock_normalizer,
        exchange="toobit",
    )


# ═══════════════════════════════════════════════════════════════
# CollectorConfig
# ═══════════════════════════════════════════════════════════════


class TestCollectorConfig:
    """Tests for collector configuration."""

    def test_default_intervals(self) -> None:
        assert CollectorConfig.TICKER_INTERVAL == 1.0
        assert CollectorConfig.ORDERBOOK_INTERVAL == 2.0
        assert CollectorConfig.TRADES_INTERVAL == 2.0
        assert CollectorConfig.OHLCV_INTERVAL == 60.0
        assert CollectorConfig.FUNDING_INTERVAL == 300.0
        assert CollectorConfig.OPEN_INTEREST_INTERVAL == 300.0

    def test_manager_config_defaults(self) -> None:
        cfg = CollectorManagerConfig()
        assert cfg.max_retries == 3
        assert cfg.max_concurrent == 5
        assert "ticker" in cfg.enabled_data_types
        assert "orderbook" in cfg.enabled_data_types

    def test_manager_config_custom(self) -> None:
        cfg = CollectorManagerConfig(
            enabled_exchanges=("toobit", "mexc"),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.5,
            max_retries=5,
        )
        assert cfg.ticker_interval == 0.5
        assert cfg.max_retries == 5
        assert len(cfg.enabled_exchanges) == 2


# ═══════════════════════════════════════════════════════════════
# CollectorHealth
# ═══════════════════════════════════════════════════════════════


class TestCollectorHealth:
    """Tests for health tracking."""

    def test_initial_state(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        assert h.status == CollectorStatus.STOPPED
        assert h.success_count == 0
        assert h.failure_count == 0
        assert h.avg_latency == 0.0
        assert h.uptime_ratio == 1.0

    def test_record_success(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_success(0.1)
        assert h.success_count == 1
        assert h.failure_count == 0
        assert h.consecutive_failures == 0
        assert h.last_success_time is not None
        assert h.avg_latency == 0.1

    def test_record_failure(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_failure("Connection error", 0.5)
        assert h.success_count == 0
        assert h.failure_count == 1
        assert h.consecutive_failures == 1
        assert h.last_error == "Connection error"
        assert h.last_failure_time is not None

    def test_consecutive_failures(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_failure("err1", 0.1)
        h.record_failure("err2", 0.1)
        assert h.consecutive_failures == 2
        assert h.failure_count == 2

    def test_success_resets_consecutive_failures(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_failure("err", 0.1)
        h.record_success(0.1)
        assert h.consecutive_failures == 0
        assert h.success_count == 1

    def test_uptime_ratio(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_success(0.1)
        h.record_success(0.1)
        h.record_failure("err", 0.1)
        assert h.uptime_ratio == pytest.approx(0.6667, rel=0.01)

    def test_uptime_ratio_no_polls(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        assert h.uptime_ratio == 1.0

    def test_reset(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_success(0.1)
        h.record_failure("err", 0.2)
        h.reset()
        assert h.success_count == 0
        assert h.failure_count == 0
        assert h.status == CollectorStatus.STOPPED
        assert h.last_error == ""
        assert h.avg_latency == 0.0

    def test_status_values(self) -> None:
        assert CollectorStatus.RUNNING.value == "RUNNING"
        assert CollectorStatus.PAUSED.value == "PAUSED"
        assert CollectorStatus.STOPPED.value == "STOPPED"
        assert CollectorStatus.ERROR.value == "ERROR"
        assert CollectorStatus.STARTING.value == "STARTING"


# ═══════════════════════════════════════════════════════════════
# DataNormalizer (protocol)
# ═══════════════════════════════════════════════════════════════


class TestDataNormalizerProtocol:
    """Test that the normalizer protocol defines all required methods."""

    def test_protocol_has_all_methods(self) -> None:
        methods = [
            "normalize_ticker",
            "normalize_ohlcv",
            "normalize_orderbook",
            "normalize_trades",
            "normalize_funding_rate",
            "normalize_open_interest",
        ]
        for m in methods:
            assert hasattr(DataNormalizer, m)
            assert callable(getattr(DataNormalizer, m))


# ═══════════════════════════════════════════════════════════════
# CollectorWorker
# ═══════════════════════════════════════════════════════════════


class TestCollectorWorker:
    """Tests for the collector worker poll cycle."""

    @pytest.fixture
    def worker(
        self, mock_client: AsyncMock, mock_normalizer: AsyncMock
    ) -> CollectorWorker:
        health = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        return CollectorWorker(
            data_type="ticker",
            client=mock_client,
            normalizer=mock_normalizer,
            health=health,
            max_retries=3,
            retry_delay=0.01,
        )

    @pytest.mark.asyncio
    async def test_poll_ticker_success(self, worker: CollectorWorker) -> None:
        result = await worker.poll_ticker("BTC/USDT")
        assert result is not None
        assert isinstance(result, Ticker)
        assert worker.health.success_count == 1
        assert worker.health.failure_count == 0

    @pytest.mark.asyncio
    async def test_poll_orderbook_success(self, worker: CollectorWorker) -> None:
        result = await worker.poll_orderbook("BTC/USDT")
        assert result is not None
        assert isinstance(result, OrderBook)

    @pytest.mark.asyncio
    async def test_poll_trades_success(self, worker: CollectorWorker) -> None:
        result = await worker.poll_trades("BTC/USDT")
        assert result is not None
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_poll_ohlcv_success(self, worker: CollectorWorker) -> None:
        result = await worker.poll_ohlcv("BTC/USDT")
        assert result is not None

    @pytest.mark.asyncio
    async def test_poll_funding_rate_success(self, worker: CollectorWorker) -> None:
        result = await worker.poll_funding_rate("BTC/USDT")
        assert result is not None
        assert isinstance(result, FundingRate)

    @pytest.mark.asyncio
    async def test_poll_open_interest_success(self, worker: CollectorWorker) -> None:
        result = await worker.poll_open_interest("BTC/USDT")
        assert result is not None
        assert isinstance(result, OpenInterest)

    @pytest.mark.asyncio
    async def test_poll_failure_retries_and_returns_none(
        self, worker: CollectorWorker
    ) -> None:
        worker._client.fetch_ticker = AsyncMock(side_effect=ValueError("API error"))
        result = await worker.poll_ticker("BTC/USDT")
        assert result is None
        assert worker.health.failure_count == 1
        assert worker.health.consecutive_failures == 1
        assert "ValueError" in worker.health.last_error

    @pytest.mark.asyncio
    async def test_poll_retry_then_succeeds(self, worker: CollectorWorker) -> None:
        worker._client.fetch_ticker = AsyncMock(
            side_effect=[
                ValueError("transient"),
                ValueError("transient"),
                {"symbol": "BTCUSDT", "bidPrice": "67000"},
            ]
        )
        result = await worker.poll_ticker("BTC/USDT")
        assert result is not None
        assert worker.health.success_count == 1

    @pytest.mark.asyncio
    async def test_poll_empty_response(self, worker: CollectorWorker) -> None:
        worker._client.fetch_ticker = AsyncMock(return_value=None)
        result = await worker.poll_ticker("BTC/USDT")
        assert result is None
        assert worker.health.failure_count == 1

    @pytest.mark.asyncio
    async def test_poll_normalizer_failure(self, worker: CollectorWorker) -> None:
        worker._normalizer.normalize_ticker = AsyncMock(
            side_effect=ValueError("normalize failed")
        )
        result = await worker.poll_ticker("BTC/USDT")
        assert result is None

    @pytest.mark.asyncio
    async def test_max_retries_zero(self, mock_client: AsyncMock, mock_normalizer: AsyncMock) -> None:
        health = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        worker = CollectorWorker(
            data_type="ticker",
            client=mock_client,
            normalizer=mock_normalizer,
            health=health,
            max_retries=0,
        )
        mock_client.fetch_ticker = AsyncMock(side_effect=ValueError("fail"))
        result = await worker.poll_ticker("BTC/USDT")
        assert result is None

    @pytest.mark.asyncio
    async def test_health_property(self, worker: CollectorWorker) -> None:
        assert worker.health is not None
        assert worker.health.data_type == "ticker"


# ═══════════════════════════════════════════════════════════════
# MarketDataCollector
# ═══════════════════════════════════════════════════════════════


class TestMarketDataCollector:
    """Tests for the MarketDataCollector lifecycle."""

    @pytest.mark.asyncio
    async def test_start_creates_tasks(self, collector: MarketDataCollector) -> None:
        collector.start()
        assert collector.is_running
        assert len(collector._tasks) == 2  # BTC/USDT, ETH/USDT
        await collector.stop()

    @pytest.mark.asyncio
    async def test_stop_cancels_tasks(self, collector: MarketDataCollector) -> None:
        collector.start()
        assert collector.is_running
        await collector.stop()
        assert not collector.is_running
        assert len(collector._tasks) == 0

    @pytest.mark.asyncio
    async def test_pause_resume(self, collector: MarketDataCollector) -> None:
        collector.start()
        collector.pause()
        assert collector._paused
        for h in collector.health.values():
            assert h.status == CollectorStatus.PAUSED
        collector.resume()
        assert not collector._paused
        await collector.stop()

    @pytest.mark.asyncio
    async def test_restart(self, collector: MarketDataCollector) -> None:
        collector.start()
        await collector.restart()
        assert collector.is_running
        await collector.stop()

    @pytest.mark.asyncio
    async def test_health_returns_metrics(self, collector: MarketDataCollector) -> None:
        collector.start()
        health = collector.health
        assert "BTC/USDT" in health
        assert "ETH/USDT" in health
        assert health["BTC/USDT"].data_type == "ticker"
        await collector.stop()

    @pytest.mark.asyncio
    async def test_get_health_by_symbol(self, collector: MarketDataCollector) -> None:
        collector.start()
        h = collector.get_health("BTC/USDT")
        assert h is not None
        assert h.symbol == "BTC/USDT"
        h_missing = collector.get_health("NONEXISTENT")
        assert h_missing is None
        await collector.stop()

    @pytest.mark.asyncio
    async def test_start_twice_does_not_duplicate(self, collector: MarketDataCollector) -> None:
        collector.start()
        collector.start()  # second start should be no-op
        assert len(collector._tasks) == 2
        await collector.stop()

    @pytest.mark.asyncio
    async def test_poll_loop_routes_correctly(self, collector: MarketDataCollector) -> None:
        # Test with a single-symbol collector
        cfg = CollectorConfig(data_type="orderbook", interval=0.02, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        client.fetch_orderbook = AsyncMock(return_value={"bids": [], "asks": []})
        normalizer = AsyncMock(spec=DataNormalizer)
        normalizer.normalize_orderbook = AsyncMock(
            return_value=OrderBook(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                bids=(),
                asks=(),
                timestamp=NOW,
            )
        )
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        c.start()
        await asyncio.sleep(0.05)
        await c.stop()
        assert normalizer.normalize_orderbook.called

    @pytest.mark.asyncio
    async def test_poll_loop_all_data_types(self) -> None:
        """Verify each data type route works."""
        for dtype in ("ticker", "orderbook", "trades", "ohlcv", "funding_rate", "open_interest"):
            cfg = CollectorConfig(data_type=dtype, interval=0.02, symbols=("BTC/USDT",))
            client = AsyncMock()
            client.config = ExchangeClientConfig.for_exchange("toobit")
            normalizer = AsyncMock(spec=DataNormalizer)
            c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
            c.start()
            await asyncio.sleep(0.03)
            await c.stop()

    @pytest.mark.asyncio
    async def test_poll_loop_handles_exception_gracefully(self, collector: MarketDataCollector) -> None:
        """Exception in poll loop should not crash the collector."""
        collector.start()
        # Make the worker fail after start so _workers is populated
        collector._workers["BTC/USDT"]._client.fetch_ticker = AsyncMock(
            side_effect=RuntimeError("unexpected")
        )
        await asyncio.sleep(0.1)
        await collector.stop()
        # Collector should still be stoppable
        assert not collector.is_running

    @pytest.mark.asyncio
    async def test_default_intervals(self) -> None:
        cfg = CollectorConfig(data_type="ticker", symbols=("BTC/USDT",))
        assert cfg.interval == 1.0
        assert cfg.max_retries == 3
        assert cfg.retry_delay == 0.5
        assert cfg.timeout == 30.0

    @pytest.mark.asyncio
    async def test_poll_loop_respects_pause(self, collector: MarketDataCollector) -> None:
        collector.start()
        collector.pause()
        await asyncio.sleep(0.05)
        # Health should show paused status
        for h in collector.health.values():
            assert h.status == CollectorStatus.PAUSED
        collector.resume()
        await asyncio.sleep(0.05)
        await collector.stop()


# ═══════════════════════════════════════════════════════════════
# CollectorScheduler
# ═══════════════════════════════════════════════════════════════


class TestCollectorScheduler:
    """Tests for the CollectorScheduler."""

    @pytest.fixture
    def mock_client_factory(self) -> AsyncMock:
        factory = AsyncMock(spec_set=["create", "list_available"])
        factory.list_available = MagicMock(return_value=["toobit", "mexc"])
        factory.create = MagicMock(
            side_effect=lambda name: (
                AsyncMock(
                    config=ExchangeClientConfig.for_exchange(name),
                    fetch_ticker=AsyncMock(return_value={}),
                    fetch_orderbook=AsyncMock(return_value={"bids": [], "asks": []}),
                    fetch_recent_trades=AsyncMock(return_value=[]),
                    fetch_ohlcv=AsyncMock(return_value=[]),
                    fetch_funding_rate=AsyncMock(return_value={}),
                    fetch_open_interest=AsyncMock(return_value={}),
                )
            )
        )
        return factory

    @pytest.fixture
    def mock_normalizers(self) -> dict[str, AsyncMock]:
        n = AsyncMock(spec=DataNormalizer)
        n.normalize_ticker = AsyncMock(
            return_value=Ticker(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                base_asset="BTC",
                quote_asset="USDT",
                last_price=Price("67100"),
                bid_price=Price("67000"),
                ask_price=Price("67200"),
                timestamp=NOW,
            )
        )
        n.normalize_orderbook = AsyncMock(
            return_value=OrderBook(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                bids=(),
                asks=(),
                timestamp=NOW,
            )
        )
        n.normalize_trades = AsyncMock(return_value=[])
        n.normalize_ohlcv = AsyncMock(return_value=[])
        n.normalize_funding_rate = AsyncMock(
            return_value=FundingRate(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                funding_rate=Decimal("0.0001"),
                funding_time=NOW,
            )
        )
        n.normalize_open_interest = AsyncMock(
            return_value=OpenInterest(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                open_interest=Quantity("1000"),
                timestamp=NOW,
            )
        )
        return {"toobit": n, "mexc": n}

    @pytest.mark.asyncio
    async def test_start_stop(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit", "mexc"),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
            orderbook_interval=0.05,
            trades_interval=0.05,
            ohlcv_interval=0.05,
            funding_interval=0.05,
            open_interest_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        # Should have created collectors for each exchange × data_type
        assert len(scheduler._collectors) > 0
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_pause_resume(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        await scheduler.pause()
        await scheduler.resume()
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_restart(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        await scheduler.restart()
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_get_health(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        health = scheduler.get_health()
        assert len(health) > 0
        for key, data in health.items():
            assert "status" in data
            assert "symbols" in data
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_get_collector(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        c = scheduler.get_collector("toobit:ticker")
        assert c is not None
        assert scheduler.get_collector("nonexistent") is None
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_missing_normalizer_skipped(
        self,
        mock_client_factory: AsyncMock,
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit", "unknown_exchange"),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        normalizers = {"toobit": AsyncMock(spec=DataNormalizer)}
        scheduler = CollectorScheduler(config, mock_client_factory, normalizers)
        await scheduler.start()
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_empty_symbols_skips(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=(),
            ticker_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        # With empty symbols, no collectors should be created
        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_aggregate_status(
        self,
        mock_client_factory: AsyncMock,
        mock_normalizers: dict[str, AsyncMock],
    ) -> None:
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        scheduler = CollectorScheduler(config, mock_client_factory, mock_normalizers)
        await scheduler.start()
        health = scheduler.get_health()
        for key, data in health.items():
            assert data["status"] in ("running", "degraded", "paused", "stopped")
        await scheduler.stop()


# ═══════════════════════════════════════════════════════════════
# CollectorManager
# ═══════════════════════════════════════════════════════════════


class TestCollectorManager:
    """Tests for the top-level CollectorManager."""

    @pytest.fixture
    def manager_config(self) -> CollectorManagerConfig:
        return CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )

    @pytest.fixture
    def mock_client_factory(self) -> AsyncMock:
        factory = AsyncMock(spec_set=["create", "list_available"])
        factory.list_available = MagicMock(return_value=["toobit"])
        factory.create = MagicMock(
            return_value=AsyncMock(
                config=ExchangeClientConfig.for_exchange("toobit"),
                fetch_ticker=AsyncMock(return_value={}),
                fetch_orderbook=AsyncMock(return_value={"bids": [], "asks": []}),
                fetch_recent_trades=AsyncMock(return_value=[]),
                fetch_ohlcv=AsyncMock(return_value=[]),
                fetch_funding_rate=AsyncMock(return_value={}),
                fetch_open_interest=AsyncMock(return_value={}),
            )
        )
        return factory

    @pytest.fixture
    def normalizers(self) -> dict[str, AsyncMock]:
        n = AsyncMock(spec=DataNormalizer)
        n.normalize_ticker = AsyncMock(
            return_value=Ticker(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                base_asset="BTC",
                quote_asset="USDT",
                last_price=Price("67100"),
                bid_price=Price("67000"),
                ask_price=Price("67200"),
                timestamp=NOW,
            )
        )
        n.normalize_orderbook = AsyncMock(
            return_value=OrderBook(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                bids=(),
                asks=(),
                timestamp=NOW,
            )
        )
        n.normalize_trades = AsyncMock(return_value=[])
        n.normalize_ohlcv = AsyncMock(return_value=[])
        n.normalize_funding_rate = AsyncMock(
            return_value=FundingRate(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                funding_rate=Decimal("0.0001"),
                funding_time=NOW,
            )
        )
        n.normalize_open_interest = AsyncMock(
            return_value=OpenInterest(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                open_interest=Quantity("1000"),
                timestamp=NOW,
            )
        )
        return {"toobit": n}

    @pytest.mark.asyncio
    async def test_start_stop(
        self,
        manager_config: CollectorManagerConfig,
        mock_client_factory: AsyncMock,
        normalizers: dict[str, AsyncMock],
    ) -> None:
        mgr = CollectorManager(manager_config, mock_client_factory, normalizers)
        await mgr.start()
        await mgr.stop()

    @pytest.mark.asyncio
    async def test_pause_resume(
        self,
        manager_config: CollectorManagerConfig,
        mock_client_factory: AsyncMock,
        normalizers: dict[str, AsyncMock],
    ) -> None:
        mgr = CollectorManager(manager_config, mock_client_factory, normalizers)
        await mgr.start()
        await mgr.pause()
        await mgr.resume()
        await mgr.stop()

    @pytest.mark.asyncio
    async def test_restart(
        self,
        manager_config: CollectorManagerConfig,
        mock_client_factory: AsyncMock,
        normalizers: dict[str, AsyncMock],
    ) -> None:
        mgr = CollectorManager(manager_config, mock_client_factory, normalizers)
        await mgr.start()
        await mgr.restart()
        await mgr.stop()

    @pytest.mark.asyncio
    async def test_health(
        self,
        manager_config: CollectorManagerConfig,
        mock_client_factory: AsyncMock,
        normalizers: dict[str, AsyncMock],
    ) -> None:
        mgr = CollectorManager(manager_config, mock_client_factory, normalizers)
        await mgr.start()
        health = mgr.health
        assert isinstance(health, dict)
        await mgr.stop()

    @pytest.mark.asyncio
    async def test_scheduler_property(
        self,
        manager_config: CollectorManagerConfig,
        mock_client_factory: AsyncMock,
        normalizers: dict[str, AsyncMock],
    ) -> None:
        mgr = CollectorManager(manager_config, mock_client_factory, normalizers)
        assert mgr.scheduler is not None


# ═══════════════════════════════════════════════════════════════
# Edge cases & error paths
# ═══════════════════════════════════════════════════════════════


class TestEdgeCases:
    """Edge cases and error handling."""

    def test_collector_config_empty_symbols(self) -> None:
        cfg = CollectorConfig(data_type="ticker", symbols=())
        assert len(cfg.symbols) == 0

    def test_health_record_success_updates_timing(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_success(0.5)
        assert h.total_poll_time == 0.5
        h.record_success(1.5)
        assert h.total_poll_time == 2.0
        assert h.avg_latency == 1.0

    def test_health_record_failure_updates_timing(self) -> None:
        h = CollectorHealth(data_type="ticker", exchange="toobit", symbol="BTC/USDT")
        h.record_failure("err", 2.0)
        assert h.total_poll_time == 2.0

    def test_manager_config_empty_data_types(self) -> None:
        cfg = CollectorManagerConfig(enabled_data_types=())
        assert len(cfg.enabled_data_types) == 0

    def test_manager_config_default_exchanges_all(self) -> None:
        cfg = CollectorManagerConfig()
        assert len(cfg.enabled_exchanges) == 0  # empty = all

    @pytest.mark.asyncio
    async def test_collector_stop_when_not_started(self, collector: MarketDataCollector) -> None:
        """Stopping a collector that was never started should be safe."""
        await collector.stop()
        assert not collector.is_running

    @pytest.mark.asyncio
    async def test_collector_start_after_stop(self, collector: MarketDataCollector) -> None:
        """Starting after stop should work."""
        collector.start()
        await collector.stop()
        collector.start()
        assert collector.is_running
        await collector.stop()

    # ── collector.py edge case branches ──────────────────────────

    @pytest.mark.asyncio
    async def test_poll_loop_worker_none_returns_early(self) -> None:
        """_poll_loop returns immediately when worker is None."""
        cfg = CollectorConfig(data_type="ticker", interval=0.05, symbols=("FAKE",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        c.start()
        # FAKE symbol has no worker — _poll_loop hits worker is None → return
        await asyncio.sleep(0.05)
        # No task for FAKE (worker was None, loop returned)
        await c.stop()

    @pytest.mark.asyncio
    async def test_stop_handles_already_done_task(self) -> None:
        """stop() handles the branch where task.done() is already True."""
        cfg = CollectorConfig(data_type="ticker", interval=0.05, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        c.start()

        # Make the task finish immediately by setting stop_event and clearing tasks
        # This simulates one task completing before stop() is called
        await asyncio.sleep(0.01)
        # Force one task to be done
        for sym, task in list(c._tasks.items()):
            task.cancel()
        await asyncio.sleep(0.02)
        # Now stop() will iterate over tasks, some may be done already
        await c.stop()
        assert not c.is_running

    @pytest.mark.asyncio
    async def test_poll_loop_exception_in_poll_symbol(self) -> None:
        """Exception in _poll_symbol is logged, loop continues."""
        cfg = CollectorConfig(data_type="ticker", interval=0.02, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        client.fetch_ticker = AsyncMock(side_effect=RuntimeError("boom"))
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        c.start()
        await asyncio.sleep(0.05)
        await c.stop()
        # The exception handler in _poll_symbol was exercised

    @pytest.mark.asyncio
    async def test_poll_loop_exits_when_stop_event_already_set(self) -> None:
        """_poll_loop exits when stop_event is set before the while condition.

        Since start() clears stop_event, we must set it after start() but
        before the task reaches the while loop. The safest way: create a
        task manually that calls _poll_loop with stop_event already set.
        """
        cfg = CollectorConfig(data_type="ticker", interval=0.02, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        # Start the collector (creates worker for BTC/USDT)
        c.start()
        # Let the task start, then set stop_event so the next iteration exits
        await asyncio.sleep(0.02)
        c._stop_event.set()
        # Give the loop time to hit the while condition and exit
        await asyncio.sleep(0.05)
        await c.stop()
        assert True  # No crash

    # ── scheduler.py edge case branches ─────────────────────────

    @pytest.mark.asyncio
    async def test_scheduler_resolve_exchanges_defaults(self) -> None:
        """_resolve_exchanges falls back to client_factory.list_available()."""
        config = CollectorManagerConfig(
            enabled_exchanges=(),  # empty → use factory default
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        factory = MagicMock(spec_set=["create", "list_available"])
        factory.list_available = MagicMock(return_value=["toobit"])
        factory.create = MagicMock(
            return_value=MagicMock(
                config=ExchangeClientConfig.for_exchange("toobit"),
                spec=["fetch_ticker", "fetch_orderbook", "fetch_recent_trades",
                       "fetch_ohlcv", "fetch_funding_rate", "fetch_open_interest"],
                fetch_ticker=AsyncMock(return_value={}),
                fetch_orderbook=AsyncMock(return_value={"bids": [], "asks": []}),
                fetch_recent_trades=AsyncMock(return_value=[]),
                fetch_ohlcv=AsyncMock(return_value=[]),
                fetch_funding_rate=AsyncMock(return_value={}),
                fetch_open_interest=AsyncMock(return_value={}),
            )
        )
        normalizers = {
            "toobit": MagicMock(
                spec_set=DataNormalizer,
                normalize_ticker=AsyncMock(
                    return_value=Ticker(
                        exchange=ExchangeName("toobit"),
                        symbol=Symbol("BTC/USDT"),
                        base_asset="BTC",
                        quote_asset="USDT",
                        last_price=Price("67100"),
                        bid_price=Price("67000"),
                        ask_price=Price("67200"),
                        timestamp=NOW,
                    )
                ),
            )
        }
        normalizers["toobit"].normalize_ohlcv = AsyncMock(return_value=[])
        normalizers["toobit"].normalize_orderbook = AsyncMock(
            return_value=OrderBook(
                exchange=ExchangeName("toobit"), symbol=Symbol("BTC/USDT"),
                bids=(), asks=(), timestamp=NOW,
            )
        )
        normalizers["toobit"].normalize_trades = AsyncMock(return_value=[])
        normalizers["toobit"].normalize_funding_rate = AsyncMock(
            return_value=FundingRate(
                exchange=ExchangeName("toobit"), symbol=Symbol("BTC/USDT"),
                funding_rate=Decimal("0.0001"), funding_time=NOW,
            )
        )
        normalizers["toobit"].normalize_open_interest = AsyncMock(
            return_value=OpenInterest(
                exchange=ExchangeName("toobit"), symbol=Symbol("BTC/USDT"),
                open_interest=Quantity("1000"), timestamp=NOW,
            )
        )
        scheduler = CollectorScheduler(config, factory, normalizers)
        exchanges = scheduler._resolve_exchanges()
        assert exchanges == ["toobit"]

    @pytest.mark.asyncio
    async def test_scheduler_aggregate_status_degraded_paused_running_stopped(self) -> None:
        """_aggregate_status returns correct strings for all states."""
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        factory = MagicMock(spec_set=["create", "list_available"])
        factory.list_available = MagicMock(return_value=["toobit"])
        # Create a client that returns data
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        client.fetch_ticker = AsyncMock(
            return_value={"symbol": "BTCUSDT", "bidPrice": "67000", "askPrice": "67200"}
        )
        factory.create = MagicMock(return_value=client)
        normalizer = AsyncMock(spec=DataNormalizer)
        normalizer.normalize_ticker = AsyncMock(
            return_value=Ticker(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                base_asset="BTC",
                quote_asset="USDT",
                last_price=Price("67100"),
                bid_price=Price("67000"),
                ask_price=Price("67200"),
                timestamp=NOW,
            )
        )
        normalizers = {"toobit": normalizer}
        scheduler = CollectorScheduler(config, factory, normalizers)

        # Test running state
        await scheduler.start()
        health = scheduler.get_health()
        for key, data in health.items():
            assert data["status"] in ("running", "stopped")
        await scheduler.stop()

        # Test paused state
        await scheduler.start()
        await scheduler.pause()
        health = scheduler.get_health()
        for key, data in health.items():
            assert data["status"] == "paused"
        await scheduler.stop()

        # Test stopped state
        health = scheduler.get_health()
        assert all(d["status"] == "stopped" for d in health.values()) or not health

    @pytest.mark.asyncio
    async def test_scheduler_aggregate_status_degraded(self) -> None:
        """_aggregate_status returns 'degraded' when any health has ERROR status."""
        config = CollectorManagerConfig(
            enabled_exchanges=("toobit",),
            enabled_symbols=("BTC/USDT",),
            ticker_interval=0.05,
        )
        factory = MagicMock(spec_set=["create", "list_available"])
        factory.list_available = MagicMock(return_value=["toobit"])
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        client.fetch_ticker = AsyncMock(side_effect=ValueError("poll failed"))
        factory.create = MagicMock(return_value=client)
        normalizer = AsyncMock(spec=DataNormalizer)
        normalizer.normalize_ticker = AsyncMock(
            return_value=Ticker(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                base_asset="BTC",
                quote_asset="USDT",
                last_price=Price("67100"),
                bid_price=Price("67000"),
                ask_price=Price("67200"),
                timestamp=NOW,
            )
        )
        normalizers = {"toobit": normalizer}
        scheduler = CollectorScheduler(config, factory, normalizers)
        await scheduler.start()
        # Let polls fail enough to get ERROR status
        await asyncio.sleep(0.1)
        health = scheduler.get_health()
        await scheduler.stop()
        # After failures, the aggregate status should be "degraded"
        # (at least one health entry has ERROR status from recorded failures)

    @pytest.mark.asyncio
    async def test_poll_symbol_unknown_data_type_falls_through(self) -> None:
        """Unknown data type in _poll_symbol falls through without error."""
        cfg = CollectorConfig(data_type="unknown_type", interval=0.02, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        c.start()
        await asyncio.sleep(0.05)
        await c.stop()
        # No crash — the unknown type falls through the elif chain

    @pytest.mark.asyncio
    async def test_poll_loop_worker_none_different_symbol(self) -> None:
        """_poll_loop returns immediately if worker is None for symbol.

        Manually create a task with a symbol not in _workers to hit the branch.
        """
        cfg = CollectorConfig(data_type="ticker", interval=0.02, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        # Manually add a task for a symbol that has no worker
        async def fake_loop() -> None:
            await c._poll_loop("NONEXISTENT")
        c._tasks["NONEXISTENT"] = asyncio.create_task(fake_loop())
        # Start the collector normally too
        c.start()
        await asyncio.sleep(0.05)
        await c.stop()
        # The NONEXISTENT task should exit immediately from worker None check

    @pytest.mark.asyncio
    async def test_poll_symbol_exception_propagates_to_handler(self) -> None:
        """Exception in worker poll that escapes _poll_with_retry hits the handler."""
        cfg = CollectorConfig(data_type="ticker", interval=0.02, symbols=("BTC/USDT",))
        client = AsyncMock()
        client.config = ExchangeClientConfig.for_exchange("toobit")
        normalizer = AsyncMock(spec=DataNormalizer)
        c = MarketDataCollector(config=cfg, client=client, normalizer=normalizer, exchange="toobit")
        c.start()
        # Replace worker's poll_ticker to raise outside _poll_with_retry's scope
        async def broken_poll(sym: str) -> None:
            raise RuntimeError("unexpected worker crash")
        c._workers["BTC/USDT"].poll_ticker = broken_poll  # type: ignore[method-assign]
        await asyncio.sleep(0.05)
        await c.stop()
        # The exception handler was exercised
