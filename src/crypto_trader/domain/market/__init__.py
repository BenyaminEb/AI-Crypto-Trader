"""Market bounded context.

Responsible for:
- Market data (price feeds, order books)
- Trading symbol definitions
- Exchange metadata
- Market events
"""

from crypto_trader.domain.market.entities import (
    Symbol,
    Exchange,
    OrderBook,
    OrderBookLevel,
    Ticker,
    Candlestick,
)
from crypto_trader.domain.market.value_objects import (
    Price,
    Volume,
    SymbolCode,
    ExchangeType,
    CandleInterval,
)
from crypto_trader.domain.market.events import (
    PriceUpdated,
    OrderBookUpdated,
    NewCandlestick,
)
from crypto_trader.domain.market.repository import MarketRepository

__all__ = [
    "Symbol",
    "Exchange",
    "OrderBook",
    "OrderBookLevel",
    "Ticker",
    "Candlestick",
    "Price",
    "Volume",
    "SymbolCode",
    "ExchangeType",
    "CandleInterval",
    "PriceUpdated",
    "OrderBookUpdated",
    "NewCandlestick",
    "MarketRepository",
]
