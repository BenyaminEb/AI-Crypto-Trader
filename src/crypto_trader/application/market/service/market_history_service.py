"""MarketHistoryService — reads historical market data from PostgreSQL.

Returns canonical domain models.
All methods are async and return sequences or None.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.market.service.market_data_health import (
    MarketDataHealth,
)
from crypto_trader.domain.market.models.enums import OrderSide
from crypto_trader.domain.market.models.models import (
    OHLCV,
    Trade,
)
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


class MarketHistoryService:
    """Reads historical market data from PostgreSQL.

    Used for charting, backtesting data, and analysis.
    """

    def __init__(
        self,
        postgres_repo: Any,
        health: MarketDataHealth,
    ) -> None:
        self._postgres = postgres_repo
        self._health = health

    async def get_ohlcv(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1m",
        limit: int = 100,
    ) -> list[OHLCV]:
        """Get historical OHLCV candles.

        Args:
            exchange: Exchange name.
            symbol: Trading pair.
            interval: Candle interval (1m, 5m, 1h, etc.).
            limit: Max candles to return.

        Returns:
            List of OHLCV models, newest first.
        """
        try:
            rows = await self._postgres.select_ohlcv(
                exchange=exchange,
                symbol=symbol,
                interval=interval,
                limit=limit,
            )
            self._health.mark_postgres_up()
            return [self._row_to_ohlcv(r) for r in rows if r is not None]
        except Exception:
            self._health.mark_postgres_down()
            return []

    async def get_recent_trades(
        self,
        exchange: str,
        symbol: str,
        limit: int = 50,
    ) -> list[Trade]:
        """Get most recent public trades.

        Args:
            exchange: Exchange name.
            symbol: Trading pair.
            limit: Max trades to return.

        Returns:
            List of Trade models, newest first.
        """
        try:
            rows = await self._postgres.select_trades(
                exchange=exchange,
                symbol=symbol,
                limit=limit,
            )
            self._health.mark_postgres_up()
            return [self._row_to_trade(r) for r in rows if r is not None]
        except Exception:
            self._health.mark_postgres_down()
            return []

    # ── Row converters ───────────────────────────────────────────

    def _row_to_ohlcv(self, row: dict[str, Any]) -> OHLCV | None:
        """Convert a PG row dict to an OHLCV model."""
        try:
            return OHLCV(
                exchange=ExchangeName(str(row.get("exchange", ""))),
                symbol=Symbol(str(row.get("symbol", ""))),
                timeframe=Timeframe(str(row.get("interval", "1m"))),
                open=Price(Decimal(str(row.get("open", 0)))),
                high=Price(Decimal(str(row.get("high", 0)))),
                low=Price(Decimal(str(row.get("low", 0)))),
                close=Price(Decimal(str(row.get("close", 0)))),
                volume=Quantity(Decimal(str(row.get("volume", 0)))),
                trades=int(row.get("trade_count", 0)),
            )
        except (ValueError, TypeError):
            return None

    def _row_to_trade(self, row: dict[str, Any]) -> Trade | None:
        """Convert a PG row dict to a Trade model."""
        try:
            return Trade(
                exchange=ExchangeName(str(row.get("exchange", ""))),
                symbol=Symbol(str(row.get("symbol", ""))),
                trade_id=str(row.get("trade_id", "")),
                side=OrderSide(row.get("side", "BUY")),
                price=Price(Decimal(str(row.get("price", 0)))),
                quantity=Quantity(Decimal(str(row.get("quantity", 0)))),
            )
        except (ValueError, TypeError):
            return None
