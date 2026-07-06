"""Bitunix exchange mock adapter."""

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


class BitunixAdapter(BaseExchangeAdapter):
    """Mock adapter for the Bitunix exchange."""

    @property
    def name(self) -> str:
        return "bitunix"

    @property
    def display_name(self) -> str:
        return "Bitunix"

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
            ExchangeMarket(symbol="XRP/USDT", base="XRP", quote="USDT"),
        ]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(
            symbol=symbol, bid=Decimal("67190"), ask=Decimal("67200"), last=Decimal("67195"),
            high=Decimal("67800"), low=Decimal("66700"), volume=Decimal("8900"),
        )

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(
            symbol=symbol,
            bids=[[Decimal("67190"), Decimal("3.2")]],
            asks=[[Decimal("67200"), Decimal("1.5")]],
        )

    async def fetch_ohlcv(
        self, symbol: str, interval: str = "1m", limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeCandle]:
        now = datetime.now(timezone.utc)
        return [ExchangeCandle(symbol=symbol, interval=interval, open_time=now, close_time=now,
                               open=Decimal("67100"), high=Decimal("67195"), low=Decimal("67090"),
                               close=Decimal("67190"), volume=Decimal("45.6"))]

    async def fetch_trades(
        self, symbol: str, limit: int = 100, since: datetime | None = None,
    ) -> list[ExchangeTrade]:
        return [ExchangeTrade(symbol=symbol, id="bitunix_trade_1", price=Decimal("67195"),
                              quantity=Decimal("0.2"), side="SELL")]

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return [
            ExchangeBalance(asset="BTC", free=Decimal("1.0"), locked=Decimal("0.2"), total=Decimal("1.2")),
            ExchangeBalance(asset="USDT", free=Decimal("5000"), locked=Decimal("200"), total=Decimal("5200")),
        ]

    async def fetch_positions(self) -> list[ExchangePosition]:
        return [ExchangePosition(symbol="BTC/USDT", side="LONG", quantity=Decimal("0.1"),
                                  entry_price=Decimal("65000"), current_price=Decimal("67195"))]

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return [ExchangeOpenOrder(id="bitunix_open_1", symbol="BTC/USDT", side="BUY",
                                   order_type="LIMIT", price=Decimal("66500"), quantity=Decimal("0.05"),
                                   filled_quantity=Decimal("0"), remaining_quantity=Decimal("0.05"),
                                   status="NEW")]

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="bitunix_order_mock_001", symbol=request.symbol,
            side=request.side, order_type=request.order_type, status="NEW",
            filled_quantity=Decimal("0"), remaining_quantity=request.quantity,
            price=request.price,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok", "order_id": exchange_order_id}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id, symbol=symbol, side="BUY",
            order_type="LIMIT", status="CANCELED",
            filled_quantity=Decimal("0"), remaining_quantity=Decimal("0.05"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (600, 60)
