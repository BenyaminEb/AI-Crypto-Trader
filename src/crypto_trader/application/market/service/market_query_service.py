"""MarketQueryService — reads latest market data from Redis cache.

Falls back to PostgreSQL if Redis is unavailable.
Returns canonical domain models.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.market.service.market_data_health import (
    MarketDataHealth,
)
from crypto_trader.domain.market.models.enums import OrderSide
from crypto_trader.domain.market.models.models import (
    FundingRate,
    Liquidation,
    OHLCV,
    OpenInterest,
    OrderBook,
    OrderBookLevel,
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


class MarketQueryService:
    """Reads latest market data.

    Tries Redis first, falls back to PostgreSQL.
    All methods return canonical domain models or None.
    """

    def __init__(
        self,
        redis_repo: Any,
        postgres_repo: Any,
        health: MarketDataHealth,
    ) -> None:
        self._redis = redis_repo
        self._postgres = postgres_repo
        self._health = health

    async def get_latest_ticker(
        self,
        exchange: str,
        symbol: str,
    ) -> Ticker | None:
        """Get latest ticker from Redis (fallback to PG)."""
        data = await self._redis.get_ticker(exchange, symbol)
        if data:
            self._health.mark_redis_up()
            return self._dict_to_ticker(data)
        self._health.mark_redis_down()
        return await self._get_ticker_from_pg(exchange, symbol)

    async def get_latest_orderbook(
        self,
        exchange: str,
        symbol: str,
    ) -> OrderBook | None:
        """Get latest order book from Redis (fallback to PG)."""
        data = await self._redis.get_orderbook(exchange, symbol)
        if data:
            self._health.mark_redis_up()
            return self._dict_to_orderbook(data)
        self._health.mark_redis_down()
        return None  # No PG fallback for order book

    async def get_latest_funding_rate(
        self,
        exchange: str,
        symbol: str,
    ) -> FundingRate | None:
        """Get latest funding rate from Redis."""
        data = await self._redis.get_ticker(exchange, symbol)
        if data and data.get("funding_rate"):
            self._health.mark_redis_up()
            return FundingRate(
                exchange=self._exchange_name(exchange),
                symbol=self._symbol(symbol),
                funding_rate=Decimal(str(data["funding_rate"])),
            )
        self._health.mark_redis_down()
        return None

    async def get_latest_open_interest(
        self,
        exchange: str,
        symbol: str,
    ) -> OpenInterest | None:
        """Get latest open interest from Redis."""
        data = await self._redis.get_ticker(exchange, symbol)
        if data and data.get("open_interest"):
            self._health.mark_redis_up()
            return OpenInterest(
                exchange=self._exchange_name(exchange),
                symbol=self._symbol(symbol),
                open_interest=Quantity(Decimal(str(data["open_interest"]))),
            )
        self._health.mark_redis_down()
        return None

    # ── Helpers ──────────────────────────────────────────────────

    async def _get_ticker_from_pg(
        self,
        exchange: str,
        symbol: str,
    ) -> Ticker | None:
        """Fallback: read latest ticker from PG."""
        try:
            rows = await self._postgres.insert_ohlcv([])  # no-op health check
            _ = rows
            return None  # No ticker storage in PG yet
        except Exception:
            self._health.mark_postgres_down()
            return None

    def _dict_to_ticker(self, data: dict[str, Any]) -> Ticker | None:
        """Convert Redis dict to canonical Ticker model."""
        try:
            bid = data.get("bid")
            ask = data.get("ask")
            last = data.get("last")
            if bid is None or ask is None or last is None:
                return None
            return Ticker(
                exchange=self._exchange_name(data.get("exchange", "")),
                symbol=self._symbol(data.get("symbol", "")),
                base_asset=data.get("symbol", "").split("/")[0] if "/" in (data.get("symbol", "")) else "",
                quote_asset=data.get("symbol", "").split("/")[1] if "/" in (data.get("symbol", "")) else "",
                last_price=Price(Decimal(str(last))),
                bid_price=Price(Decimal(str(bid))),
                ask_price=Price(Decimal(str(ask))),
                volume_base=Quantity(Decimal(str(data.get("volume", 0)))) if data.get("volume") else None,
                high_24h=Price(Decimal(str(data["high_24h"]))) if data.get("high_24h") else None,
                low_24h=Price(Decimal(str(data["low_24h"]))) if data.get("low_24h") else None,
            )
        except (ValueError, TypeError) as exc:
            return None

    def _dict_to_orderbook(self, data: dict[str, Any]) -> OrderBook | None:
        """Convert Redis dict to canonical OrderBook model."""
        try:
            raw_bids = data.get("bids", [])
            raw_asks = data.get("asks", [])
            if not raw_bids or not raw_asks:
                return None
            bids = tuple(
                OrderBookLevel(price=Price(Decimal(str(p))), quantity=Quantity(Decimal(str(q))))
                for p, q in raw_bids[:10]
            )
            asks = tuple(
                OrderBookLevel(price=Price(Decimal(str(p))), quantity=Quantity(Decimal(str(q))))
                for p, q in raw_asks[:10]
            )
            return OrderBook(
                exchange=self._exchange_name(data.get("exchange", "")),
                symbol=self._symbol(data.get("symbol", "")),
                bids=bids,
                asks=asks,
            )
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _exchange_name(name: str) -> ExchangeName:
        return ExchangeName(name)

    @staticmethod
    def _symbol(value: str) -> Symbol:
        return Symbol(value)
