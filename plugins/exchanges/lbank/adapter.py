"""LBank exchange mock adapter."""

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


class LbankAdapter(BaseExchangeAdapter):
    """Mock adapter for the LBank exchange."""

    @property
    def name(self) -> str:
        return "lbank"

    @property
    def display_name(self) -> str:
        return "LBank"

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
            ExchangeMarket(symbol="LTC/USDT", base="LTC", quote="USDT"),
            ExchangeMarket(symbol="ADA/USDT", base="ADA", quote="USDT"),
        ]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(
            symbol=symbol, bid=Decimal("67180"), ask=Decimal("67210"), last=Decimal("67195"),
            high=Decimal("67700"), low=Decimal("66800"), volume=Decimal("12500"),
        )

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(
            symbol=symbol,
            bids=[[Decimal("67180"), Decimal("5.0")]],
            asks=[[Decimal("67210"), Decimal("2.0")]],
        )

    async def fetch_ohlcv(
        self, symbol: str, interval: str = "1m", limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        now = datetime.now(timezone.utc)
        return [ExchangeCandle(symbol=symbol, interval=interval, open_time=now, close_time=now,
                               open=Decimal("67100"), high=Decimal("67195"), low=Decimal("67080"),
                               close=Decimal("67190"), volume=Decimal("67.8"))]

    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeTrade]:
        return [
            ExchangeTrade(symbol=symbol, id="lbank_trade_1", price=Decimal("67195"), quantity=Decimal("1.0"), side="BUY"),
            ExchangeTrade(symbol=symbol, id="lbank_trade_2", price=Decimal("67200"), quantity=Decimal("0.5"), side="SELL"),
        ]

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return [
            ExchangeBalance(asset="BTC", free=Decimal("0.8"), locked=Decimal("0.05"), total=Decimal("0.85")),
            ExchangeBalance(asset="USDT", free=Decimal("15000"), locked=Decimal("300"), total=Decimal("15300")),
            ExchangeBalance(asset="LTC", free=Decimal("10"), locked=Decimal("0"), total=Decimal("10")),
        ]

    async def fetch_positions(self) -> list[ExchangePosition]:
        return []

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return []

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="lbank_order_mock_001", symbol=request.symbol,
            side=request.side, order_type=request.order_type, status="NEW",
            filled_quantity=Decimal("0"), remaining_quantity=request.quantity,
            price=request.price,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok", "order_id": exchange_order_id}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id, symbol=symbol, side="SELL",
            order_type="LIMIT", status="NEW",
            filled_quantity=Decimal("0"), remaining_quantity=Decimal("0.1"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (600, 60)
