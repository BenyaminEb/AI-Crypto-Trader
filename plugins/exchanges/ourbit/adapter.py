"""Ourbit exchange mock adapter."""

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


class OurbitAdapter(BaseExchangeAdapter):
    """Mock adapter for the Ourbit exchange."""

    @property
    def name(self) -> str:
        return "ourbit"

    @property
    def display_name(self) -> str:
        return "Ourbit"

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
            ExchangeMarket(symbol="BNB/USDT", base="BNB", quote="USDT"),
            ExchangeMarket(symbol="DOT/USDT", base="DOT", quote="USDT"),
        ]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(
            symbol=symbol, bid=Decimal("67200"), ask=Decimal("67208"), last=Decimal("67204"),
            high=Decimal("67950"), low=Decimal("66650"), volume=Decimal("19800"),
        )

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(
            symbol=symbol,
            bids=[[Decimal("67200"), Decimal("4.0")]],
            asks=[[Decimal("67208"), Decimal("1.8")]],
        )

    async def fetch_ohlcv(
        self, symbol: str, interval: str = "1m", limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        now = datetime.now(timezone.utc)
        return [ExchangeCandle(symbol=symbol, interval=interval, open_time=now, close_time=now,
                               open=Decimal("67150"), high=Decimal("67204"), low=Decimal("67120"),
                               close=Decimal("67190"), volume=Decimal("88.8"))]

    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeTrade]:
        return [
            ExchangeTrade(symbol=symbol, id="ourbit_trade_1", price=Decimal("67204"), quantity=Decimal("0.8"), side="BUY"),
        ]

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return [
            ExchangeBalance(asset="BTC", free=Decimal("0.4"), locked=Decimal("0.1"), total=Decimal("0.5")),
            ExchangeBalance(asset="USDT", free=Decimal("8000"), locked=Decimal("500"), total=Decimal("8500")),
            ExchangeBalance(asset="BNB", free=Decimal("50"), locked=Decimal("0"), total=Decimal("50")),
        ]

    async def fetch_positions(self) -> list[ExchangePosition]:
        return [ExchangePosition(symbol="BTC/USDT", side="SHORT", quantity=Decimal("0.05"),
                                  entry_price=Decimal("68000"), current_price=Decimal("67204"),
                                  unrealized_pnl=Decimal("39.80"))]

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return [ExchangeOpenOrder(id="ourbit_open_1", symbol="ETH/USDT", side="SELL",
                                   order_type="LIMIT", price=Decimal("3500"), quantity=Decimal("0.5"),
                                   filled_quantity=Decimal("0"), remaining_quantity=Decimal("0.5"),
                                   status="NEW")]

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="ourbit_order_mock_001", symbol=request.symbol,
            side=request.side, order_type=request.order_type, status="NEW",
            filled_quantity=Decimal("0"), remaining_quantity=request.quantity,
            price=request.price,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok", "order_id": exchange_order_id}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id, symbol=symbol, side="SELL",
            order_type="LIMIT", status="PARTIALLY_FILLED",
            filled_quantity=Decimal("0.2"), remaining_quantity=Decimal("0.3"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (600, 60)
