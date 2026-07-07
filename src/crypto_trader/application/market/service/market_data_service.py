"""MarketDataService — single read API for all market data.

Facade combining live (Redis) and historical (PostgreSQL) queries.
Returns canonical domain models or MarketSnapshot.
Nothing outside this layer accesses repositories directly.
"""
from __future__ import annotations

from typing import Any

from crypto_trader.application.market.service.market_data_health import (
    MarketDataHealth,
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
from crypto_trader.domain.market.models.models import (
    FundingRate,
    Liquidation,
    OHLCV,
    OpenInterest,
    OrderBook,
    Ticker,
    Trade,
)


class MarketDataService:
    """Single read API for all market data.

    Usage::

        service = MarketDataService(
            query_service=MarketQueryService(redis_repo, pg_repo, health),
            history_service=MarketHistoryService(pg_repo, health),
            health=health,
        )

        ticker = await service.get_latest_ticker("toobit", "BTC/USDT")
        snapshot = await service.get_market_snapshot("toobit", "BTC/USDT")
    """

    def __init__(
        self,
        query_service: MarketQueryService,
        history_service: MarketHistoryService,
        health: MarketDataHealth,
    ) -> None:
        self._query = query_service
        self._history = history_service
        self._health = health

    @property
    def health(self) -> MarketDataHealth:
        return self._health

    async def get_latest_ticker(
        self,
        exchange: str,
        symbol: str,
    ) -> Ticker | None:
        """Get latest ticker for a symbol."""
        return await self._query.get_latest_ticker(exchange, symbol)

    async def get_latest_orderbook(
        self,
        exchange: str,
        symbol: str,
    ) -> OrderBook | None:
        """Get latest order book snapshot."""
        return await self._query.get_latest_orderbook(exchange, symbol)

    async def get_recent_trades(
        self,
        exchange: str,
        symbol: str,
        limit: int = 50,
    ) -> list[Trade]:
        """Get most recent public trades."""
        return await self._history.get_recent_trades(exchange, symbol, limit)

    async def get_latest_funding_rate(
        self,
        exchange: str,
        symbol: str,
    ) -> FundingRate | None:
        """Get latest funding rate."""
        return await self._query.get_latest_funding_rate(exchange, symbol)

    async def get_latest_open_interest(
        self,
        exchange: str,
        symbol: str,
    ) -> OpenInterest | None:
        """Get latest open interest."""
        return await self._query.get_latest_open_interest(exchange, symbol)

    async def get_ohlcv(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1m",
        limit: int = 100,
    ) -> list[OHLCV]:
        """Get historical OHLCV candles."""
        return await self._history.get_ohlcv(exchange, symbol, interval, limit)

    async def get_market_snapshot(
        self,
        exchange: str,
        symbol: str,
    ) -> MarketSnapshot:
        """Get aggregated market state for a symbol.

        Combines all available data into a single snapshot.
        Individual fields may be None if unavailable.
        """
        ticker_task = self._query.get_latest_ticker(exchange, symbol)
        orderbook_task = self._query.get_latest_orderbook(exchange, symbol)
        trades_task = self._history.get_recent_trades(exchange, symbol, limit=10)
        funding_task = self._query.get_latest_funding_rate(exchange, symbol)
        oi_task = self._query.get_latest_open_interest(exchange, symbol)

        ticker, orderbook, trades, funding, oi = await self._gather(
            ticker_task, orderbook_task, trades_task, funding_task, oi_task,
        )

        return MarketSnapshot(
            exchange=exchange,
            symbol=symbol,
            ticker=ticker,
            orderbook=orderbook,
            recent_trades=tuple(trades) if trades else (),
            funding_rate=funding,
            open_interest=oi,
        )

    async def health_dict(self) -> dict[str, Any]:
        """Return health state as dict."""
        return self._health.to_dict()

    @staticmethod
    async def _gather(*tasks: Any) -> tuple[Any, ...]:
        """Gather tasks, returning None for any that failed."""
        results = []
        for t in tasks:
            try:
                results.append(await t)
            except Exception:
                results.append(None)
        return tuple(results)
