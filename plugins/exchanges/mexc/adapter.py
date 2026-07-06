"""MEXC exchange mock adapter."""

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


class MexcAdapter(BaseExchangeAdapter):
    """Mock adapter for the MEXC exchange."""

    @property
    def name(self) -> str:
        return "mexc"

    @property
    def display_name(self) -> str:
        return "MEXC"

    async def connect(self) -> None:
        self._is_connected = True

    async def disconnect(self) -> None:
        self._is_connected = False

    async def ping(self) -> bool:
        return True

    async def load_markets(self) -> list[ExchangeMarket]:
        return [
            ExchangeMarket(symbol="BTC/USDT", base="BTC", quote="USDT"),
            ExchangeMarket(symbol="ETH/USDT", base="ETH", quote="USDT"),
            ExchangeMarket(symbol="SOL/USDT", base="SOL", quote="USDT"),
            ExchangeMarket(symbol="DOGE/USDT", base="DOGE", quote="USDT"),
        ]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(
            symbol=symbol,
            bid=Decimal("67195.00"),
            ask=Decimal("67205.00"),
            last=Decimal("67200.00"),
            high=Decimal("67900.00"),
            low=Decimal("66600.00"),
            volume=Decimal("28100.0"),
        )

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(
            symbol=symbol,
            bids=[[Decimal("67195.00"), Decimal("2.1")]],
            asks=[[Decimal("67205.00"), Decimal("1.0")]],
        )

    async def fetch_ohlcv(
        self,
        symbol: str,
        interval: str = "1m",
        limit: int = 100,
        since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        now = datetime.now(timezone.utc)
        return [ExchangeCandle(symbol=symbol, interval=interval, open_time=now, close_time=now, open=Decimal("67100"), high=Decimal("67200"), low=Decimal("67080"), close=Decimal("67190"), volume=Decimal("98.2"))]

    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None
    ) -> list[ExchangeTrade]:
        return [ExchangeTrade(symbol=symbol, id="mexc_trade_1", price=Decimal("67200"), quantity=Decimal("1.0"), side="BUY")]

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return [
            ExchangeBalance(asset="BTC", free=Decimal("0.3"), locked=Decimal("0"), total=Decimal("0.3")),
            ExchangeBalance(asset="USDT", free=Decimal("20000"), locked=Decimal("1000"), total=Decimal("21000")),
        ]

    async def fetch_positions(self) -> list[ExchangePosition]:
        return []

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return []

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="mexc_order_mock_001",
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            status="FILLED",
            filled_quantity=request.quantity,
            remaining_quantity=Decimal("0"),
            price=request.price,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok", "order_id": exchange_order_id}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id, symbol=symbol, side="BUY", order_type="LIMIT",
            status="FILLED", filled_quantity=Decimal("0.01"), remaining_quantity=Decimal("0"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (1200, 60)
