"""KCEX exchange mock adapter."""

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


class KcexAdapter(BaseExchangeAdapter):
    """Mock adapter for the KCEX exchange."""

    @property
    def name(self) -> str:
        return "kcex"

    @property
    def display_name(self) -> str:
        return "KCEX"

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
            ExchangeMarket(symbol="AVAX/USDT", base="AVAX", quote="USDT"),
        ]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(
            symbol=symbol, bid=Decimal("67210"), ask=Decimal("67220"), last=Decimal("67215"),
            high=Decimal("68100"), low=Decimal("66400"), volume=Decimal("7200"),
        )

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(
            symbol=symbol,
            bids=[[Decimal("67210"), Decimal("1.0")]],
            asks=[[Decimal("67220"), Decimal("0.5")]],
        )

    async def fetch_ohlcv(
        self, symbol: str, interval: str = "1m", limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        now = datetime.now(timezone.utc)
        return [ExchangeCandle(symbol=symbol, interval=interval, open_time=now, close_time=now,
                               open=Decimal("67100"), high=Decimal("67215"), low=Decimal("67100"),
                               close=Decimal("67210"), volume=Decimal("33.3"))]

    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeTrade]:
        return [ExchangeTrade(symbol=symbol, id="kcex_trade_1", price=Decimal("67215"),
                              quantity=Decimal("0.1"), side="BUY")]

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return [
            ExchangeBalance(asset="BTC", free=Decimal("0.2"), locked=Decimal("0"), total=Decimal("0.2")),
            ExchangeBalance(asset="USDT", free=Decimal("30000"), locked=Decimal("0"), total=Decimal("30000")),
        ]

    async def fetch_positions(self) -> list[ExchangePosition]:
        return []

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return []

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="kcex_order_mock_001", symbol=request.symbol,
            side=request.side, order_type=request.order_type, status="FILLED",
            filled_quantity=request.quantity, remaining_quantity=Decimal("0"),
            price=request.price,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok", "order_id": exchange_order_id}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id, symbol=symbol, side="BUY",
            order_type="MARKET", status="FILLED",
            filled_quantity=Decimal("0.01"), remaining_quantity=Decimal("0"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (300, 60)
