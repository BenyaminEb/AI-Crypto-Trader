"""Toobit exchange mock adapter.

This is a MOCK adapter used for development and testing.
It simulates exchange responses without making network calls.
Real implementation will replace this in Phase 3.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.infrastructure.exchange.base import (
    BaseExchangeAdapter,
    ExchangeBalance,
    ExchangeCandle,
    ExchangeMarket,
    ExchangeOpenOrder,
    ExchangeOrderBook,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    ExchangePosition,
    ExchangeTicker,
    ExchangeTrade,
)


class ToobitAdapter(BaseExchangeAdapter):
    """Mock adapter for the Toobit exchange."""

    @property
    def name(self) -> str:
        return "toobit"

    @property
    def display_name(self) -> str:
        return "Toobit"

    async def connect(self) -> None:
        self._is_connected = True

    async def disconnect(self) -> None:
        self._is_connected = False

    async def ping(self) -> bool:
        return True

    async def load_markets(self) -> list[ExchangeMarket]:
        return [
            ExchangeMarket(
                symbol="BTC/USDT",
                base="BTC",
                quote="USDT",
                price_precision=2,
                quantity_precision=6,
            ),
            ExchangeMarket(
                symbol="ETH/USDT",
                base="ETH",
                quote="USDT",
                price_precision=2,
                quantity_precision=5,
            ),
            ExchangeMarket(
                symbol="SOL/USDT",
                base="SOL",
                quote="USDT",
                price_precision=3,
                quantity_precision=4,
            ),
        ]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(
            symbol=symbol,
            bid=Decimal("67200.00"),
            ask=Decimal("67210.00"),
            last=Decimal("67205.00"),
            high=Decimal("68000.00"),
            low=Decimal("66500.00"),
            volume=Decimal("15234.5"),
            quote_volume=Decimal("1023456789"),
            change_24h=Decimal("345.00"),
            change_percent_24h=Decimal("0.52"),
        )

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(
            symbol=symbol,
            bids=[[Decimal("67200.00"), Decimal("1.5")], [Decimal("67190.00"), Decimal("2.3")]],
            asks=[[Decimal("67210.00"), Decimal("0.8")], [Decimal("67220.00"), Decimal("1.2")]],
        )

    async def fetch_ohlcv(
        self,
        symbol: str,
        interval: str = "1m",
        limit: int = 100,
        since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        now = datetime.now(timezone.utc)
        return [
            ExchangeCandle(
                symbol=symbol,
                interval=interval,
                open_time=now,
                close_time=now,
                open=Decimal("67100"),
                high=Decimal("67200"),
                low=Decimal("67050"),
                close=Decimal("67180"),
                volume=Decimal("123.4"),
            ),
        ]

    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None
    ) -> list[ExchangeTrade]:
        return [
            ExchangeTrade(
                symbol=symbol,
                id="toobit_trade_1",
                price=Decimal("67200.00"),
                quantity=Decimal("0.5"),
                side="BUY",
            ),
            ExchangeTrade(
                symbol=symbol,
                id="toobit_trade_2",
                price=Decimal("67205.00"),
                quantity=Decimal("0.3"),
                side="SELL",
            ),
        ]

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return [
            ExchangeBalance(asset="BTC", free=Decimal("0.5"), locked=Decimal("0.1"), total=Decimal("0.6")),
            ExchangeBalance(asset="USDT", free=Decimal("10000"), locked=Decimal("500"), total=Decimal("10500")),
            ExchangeBalance(asset="ETH", free=Decimal("5.0"), locked=Decimal("0"), total=Decimal("5.0")),
        ]

    async def fetch_positions(self) -> list[ExchangePosition]:
        return []

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return []

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="toobit_order_mock_001",
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            status="NEW",
            filled_quantity=Decimal("0"),
            remaining_quantity=request.quantity,
            price=request.price,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok", "order_id": exchange_order_id}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id,
            symbol=symbol,
            side="BUY",
            order_type="LIMIT",
            status="CANCELED",
            filled_quantity=Decimal("0"),
            remaining_quantity=Decimal("0.01"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (1200, 60)
