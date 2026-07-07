"""Tests for Phase 3.7 — Market Data Service Layer.

Covers:
- MarketSnapshot
- MarketDataHealth
- MarketQueryService (Redis read, PG fallback, conversion)
- MarketHistoryService (PG read, row conversion)
- MarketDataService (facade, snapshot gathering, error isolation)
"""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from crypto_trader.application.market.service.market_data_health import (
    MarketDataHealth,
)
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.market.service.market_history_service import (
    MarketHistoryService,
)
from crypto_trader.application.market.service.market_query_service import (
    MarketQueryService,
)
from crypto_trader.application.market.service.market_snapshot import (
    MarketSnapshot,
)
from crypto_trader.domain.market.models.enums import OrderSide
from crypto_trader.domain.market.models.models import (
    OHLCV,
    Ticker,
    Trade,
)
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ======================================================================
# FIXTURES
# ======================================================================


@pytest.fixture
def mock_redis() -> MagicMock:
    r = MagicMock()
    r.get_ticker = AsyncMock(return_value=None)
    r.get_orderbook = AsyncMock(return_value=None)
    return r


@pytest.fixture
def mock_pg() -> MagicMock:
    p = MagicMock()
    p.select_ohlcv = AsyncMock(return_value=[])
    p.select_trades = AsyncMock(return_value=[])
    return p


@pytest.fixture
def health() -> MarketDataHealth:
    return MarketDataHealth()


@pytest.fixture
def query_service(
    mock_redis: MagicMock,
    mock_pg: MagicMock,
    health: MarketDataHealth,
) -> MarketQueryService:
    return MarketQueryService(mock_redis, mock_pg, health)


@pytest.fixture
def history_service(
    mock_pg: MagicMock,
    health: MarketDataHealth,
) -> MarketHistoryService:
    return MarketHistoryService(mock_pg, health)


@pytest.fixture
def data_service(
    query_service: MarketQueryService,
    history_service: MarketHistoryService,
    health: MarketDataHealth,
) -> MarketDataService:
    return MarketDataService(query_service, history_service, health)


# ======================================================================
# MARKET SNAPSHOT TESTS
# ======================================================================


class TestMarketSnapshot:
    """Aggregated market state model."""

    def test_empty_snapshot(self) -> None:
        snap = MarketSnapshot(exchange="toobit", symbol="BTC/USDT")
        assert snap.exchange == "toobit"
        assert snap.symbol == "BTC/USDT"
        assert snap.ticker is None
        assert snap.has_ticker is False
        assert snap.has_orderbook is False

    def test_snapshot_with_ticker(self) -> None:
        ticker = Ticker(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price(Decimal("50000")),
            bid_price=Price(Decimal("49999")),
            ask_price=Price(Decimal("50001")),
        )
        snap = MarketSnapshot(
            exchange="toobit",
            symbol="BTC/USDT",
            ticker=ticker,
        )
        assert snap.has_ticker is True
        assert snap.ticker is ticker

    def test_to_dict(self) -> None:
        snap = MarketSnapshot(exchange="toobit", symbol="BTC/USDT")
        d = snap.to_dict()
        assert d["exchange"] == "toobit"
        assert d["symbol"] == "BTC/USDT"


# ======================================================================
# MARKET DATA HEALTH TESTS
# ======================================================================


class TestMarketDataHealth:
    """Backend connectivity tracking."""

    def test_initial_healthy(self) -> None:
        h = MarketDataHealth()
        assert h.healthy is True
        assert h.redis_connected is True
        assert h.postgres_connected is True

    def test_redis_down(self) -> None:
        h = MarketDataHealth()
        h.mark_redis_down()
        assert h.redis_connected is False
        assert h.healthy is True  # PG still up

    def test_both_down(self) -> None:
        h = MarketDataHealth()
        h.mark_redis_down()
        h.mark_postgres_down()
        assert h.healthy is False

    def test_recovery(self) -> None:
        h = MarketDataHealth()
        h.mark_redis_down()
        assert h.redis_connected is False
        h.mark_redis_up()
        assert h.redis_connected is True

    def test_to_dict(self) -> None:
        h = MarketDataHealth()
        h.mark_redis_down()
        d = h.to_dict()
        assert d["redis_connected"] is False
        assert d["postgres_connected"] is True
        assert d["healthy"] is True
        assert d["last_check"] is not None


# ======================================================================
# MARKET QUERY SERVICE TESTS
# ======================================================================


class TestMarketQueryService:
    """Latest data reads from Redis with PG fallback."""

    @pytest.mark.asyncio
    async def test_get_ticker_from_redis(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
            "volume": "100.5",
            "high_24h": "51000",
            "low_24h": "49000",
        }
        ticker = await query_service.get_latest_ticker("toobit", "BTC/USDT")
        assert ticker is not None
        assert ticker.bid_price.value == Decimal("50000")
        assert ticker.ask_price.value == Decimal("50001")
        assert ticker.last_price.value == Decimal("50000.5")

    @pytest.mark.asyncio
    async def test_get_ticker_redis_miss(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
    ) -> None:
        mock_redis.get_ticker.return_value = None
        ticker = await query_service.get_latest_ticker("toobit", "BTC/USDT")
        assert ticker is None

    @pytest.mark.asyncio
    async def test_get_orderbook_from_redis(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
    ) -> None:
        mock_redis.get_orderbook.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bids": [["50000", "1.0"], ["49900", "2.0"]],
            "asks": [["50001", "1.5"], ["50100", "2.5"]],
        }
        ob = await query_service.get_latest_orderbook("toobit", "BTC/USDT")
        assert ob is not None
        assert len(ob.bids) == 2
        assert ob.best_bid is not None
        assert ob.best_bid.price.value == Decimal("50000")

    @pytest.mark.asyncio
    async def test_get_orderbook_redis_miss(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
    ) -> None:
        mock_redis.get_orderbook.return_value = None
        ob = await query_service.get_latest_orderbook("toobit", "BTC/USDT")
        assert ob is None

    @pytest.mark.asyncio
    async def test_redis_down_marks_health(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
        health: MarketDataHealth,
    ) -> None:
        mock_redis.get_ticker.return_value = None
        await query_service.get_latest_ticker("toobit", "BTC/USDT")
        assert health.redis_connected is False

    @pytest.mark.asyncio
    async def test_redis_up_marks_health(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
        health: MarketDataHealth,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
        }
        health.mark_redis_down()
        await query_service.get_latest_ticker("toobit", "BTC/USDT")
        assert health.redis_connected is True

    @pytest.mark.asyncio
    async def test_get_funding_rate(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
            "funding_rate": "0.0001",
        }
        fr = await query_service.get_latest_funding_rate("toobit", "BTC/USDT")
        assert fr is not None
        assert fr.funding_rate == Decimal("0.0001")

    @pytest.mark.asyncio
    async def test_get_open_interest(
        self,
        mock_redis: MagicMock,
        query_service: MarketQueryService,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
            "open_interest": "1500.5",
        }
        oi = await query_service.get_latest_open_interest("toobit", "BTC/USDT")
        assert oi is not None
        assert oi.open_interest.value == Decimal("1500.5")


# ======================================================================
# MARKET HISTORY SERVICE TESTS
# ======================================================================


class TestMarketHistoryService:
    """Historical data reads from PostgreSQL."""

    @pytest.mark.asyncio
    async def test_get_ohlcv(
        self,
        mock_pg: MagicMock,
        history_service: MarketHistoryService,
    ) -> None:
        mock_pg.select_ohlcv.return_value = [
            {
                "exchange": "toobit",
                "symbol": "BTC/USDT",
                "interval": "1m",
                "open": "50000",
                "high": "50100",
                "low": "49900",
                "close": "50050",
                "volume": "100",
                "trade_count": 50,
            },
        ]
        candles = await history_service.get_ohlcv("toobit", "BTC/USDT", "1m", 10)
        assert len(candles) == 1
        assert candles[0].open.value == Decimal("50000")
        assert candles[0].high.value == Decimal("50100")
        assert candles[0].close.value == Decimal("50050")

    @pytest.mark.asyncio
    async def test_get_ohlcv_empty(
        self,
        mock_pg: MagicMock,
        history_service: MarketHistoryService,
    ) -> None:
        mock_pg.select_ohlcv.return_value = []
        candles = await history_service.get_ohlcv("toobit", "BTC/USDT")
        assert candles == []

    @pytest.mark.asyncio
    async def test_get_ohlcv_pg_error(
        self,
        mock_pg: MagicMock,
        history_service: MarketHistoryService,
    ) -> None:
        mock_pg.select_ohlcv.side_effect = Exception("PG down")
        candles = await history_service.get_ohlcv("toobit", "BTC/USDT")
        assert candles == []

    @pytest.mark.asyncio
    async def test_get_recent_trades(
        self,
        mock_pg: MagicMock,
        history_service: MarketHistoryService,
    ) -> None:
        mock_pg.select_trades.return_value = [
            {
                "exchange": "toobit",
                "symbol": "BTC/USDT",
                "trade_id": "12345",
                "side": "BUY",
                "price": "50000",
                "quantity": "0.5",
            },
        ]
        trades = await history_service.get_recent_trades("toobit", "BTC/USDT", 10)
        assert len(trades) == 1
        assert trades[0].trade_id == "12345"
        assert trades[0].side == OrderSide.BUY

    @pytest.mark.asyncio
    async def test_get_recent_trades_empty(
        self,
        mock_pg: MagicMock,
        history_service: MarketHistoryService,
    ) -> None:
        mock_pg.select_trades.return_value = []
        trades = await history_service.get_recent_trades("toobit", "BTC/USDT")
        assert trades == []

    @pytest.mark.asyncio
    async def test_get_recent_trades_pg_error(
        self,
        mock_pg: MagicMock,
        history_service: MarketHistoryService,
    ) -> None:
        mock_pg.select_trades.side_effect = Exception("PG down")
        trades = await history_service.get_recent_trades("toobit", "BTC/USDT")
        assert trades == []


# ======================================================================
# MARKET DATA SERVICE TESTS
# ======================================================================


class TestMarketDataService:
    """Facade combining query + history services."""

    @pytest.mark.asyncio
    async def test_get_ticker(
        self,
        data_service: MarketDataService,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
        }
        ticker = await data_service.get_latest_ticker("toobit", "BTC/USDT")
        assert ticker is not None

    @pytest.mark.asyncio
    async def test_get_orderbook(
        self,
        data_service: MarketDataService,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get_orderbook.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bids": [["50000", "1.0"]],
            "asks": [["50001", "1.5"]],
        }
        ob = await data_service.get_latest_orderbook("toobit", "BTC/USDT")
        assert ob is not None

    @pytest.mark.asyncio
    async def test_get_recent_trades(
        self,
        data_service: MarketDataService,
        mock_pg: MagicMock,
    ) -> None:
        mock_pg.select_trades.return_value = [
            {
                "exchange": "toobit",
                "symbol": "BTC/USDT",
                "trade_id": "12345",
                "side": "BUY",
                "price": "50000",
                "quantity": "0.5",
            },
        ]
        trades = await data_service.get_recent_trades("toobit", "BTC/USDT")
        assert len(trades) == 1

    @pytest.mark.asyncio
    async def test_get_ohlcv(
        self,
        data_service: MarketDataService,
        mock_pg: MagicMock,
    ) -> None:
        mock_pg.select_ohlcv.return_value = [
            {
                "exchange": "toobit",
                "symbol": "BTC/USDT",
                "interval": "1m",
                "open": "50000",
                "high": "50100",
                "low": "49900",
                "close": "50050",
                "volume": "100",
                "trade_count": 50,
            },
        ]
        candles = await data_service.get_ohlcv("toobit", "BTC/USDT")
        assert len(candles) == 1

    @pytest.mark.asyncio
    async def test_get_funding_rate(
        self,
        data_service: MarketDataService,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
            "funding_rate": "0.0001",
        }
        fr = await data_service.get_latest_funding_rate("toobit", "BTC/USDT")
        assert fr is not None

    @pytest.mark.asyncio
    async def test_get_open_interest(
        self,
        data_service: MarketDataService,
        mock_redis: MagicMock,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
            "open_interest": "1500.5",
        }
        oi = await data_service.get_latest_open_interest("toobit", "BTC/USDT")
        assert oi is not None

    @pytest.mark.asyncio
    async def test_get_market_snapshot(
        self,
        data_service: MarketDataService,
        mock_redis: MagicMock,
        mock_pg: MagicMock,
    ) -> None:
        mock_redis.get_ticker.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bid": "50000",
            "ask": "50001",
            "last": "50000.5",
            "volume": "100",
        }
        mock_redis.get_orderbook.return_value = {
            "exchange": "toobit",
            "symbol": "BTC/USDT",
            "bids": [["50000", "1.0"]],
            "asks": [["50001", "1.5"]],
        }
        mock_pg.select_trades.return_value = [
            {
                "exchange": "toobit",
                "symbol": "BTC/USDT",
                "trade_id": "12345",
                "side": "BUY",
                "price": "50000",
                "quantity": "0.5",
            },
        ]

        snap = await data_service.get_market_snapshot("toobit", "BTC/USDT")
        assert snap.exchange == "toobit"
        assert snap.ticker is not None
        assert snap.orderbook is not None
        assert len(snap.recent_trades) == 1

    @pytest.mark.asyncio
    async def test_snapshot_partial_failure(
        self,
        data_service: MarketDataService,
        mock_redis: MagicMock,
        mock_pg: MagicMock,
    ) -> None:
        """Snapshot should work even when some backends fail."""
        mock_redis.get_ticker.side_effect = Exception("Redis down")
        mock_redis.get_orderbook.return_value = None
        mock_pg.select_trades.side_effect = Exception("PG down")

        snap = await data_service.get_market_snapshot("toobit", "BTC/USDT")
        assert snap.exchange == "toobit"
        assert snap.ticker is None  # Redis failed
        assert snap.orderbook is None
        assert len(snap.recent_trades) == 0  # PG failed

    @pytest.mark.asyncio
    async def test_health_dict(
        self,
        data_service: MarketDataService,
    ) -> None:
        d = await data_service.health_dict()
        assert "redis_connected" in d
        assert "postgres_connected" in d
        assert "healthy" in d
