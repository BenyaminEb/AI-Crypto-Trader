"""Canonical market data models.

This package defines the **canonical**, exchange-normalised data types
that all exchange adapters must produce and the core engine consumes.

**Key principle:** No exchange-specific payload may pass beyond the
adapter layer. Every adapter normalises exchange-specific responses
into these types before returning them.

The rest of the system never knows which exchange produced the data.
"""

from __future__ import annotations

from crypto_trader.domain.market.models.enums import AssetType, MarketType, OrderSide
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
    Money,
    Percentage,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)

__all__ = [
    # Enums
    "AssetType",
    "MarketType",
    "OrderSide",
    # Value objects
    "ExchangeName",
    "Money",
    "Percentage",
    "Price",
    "Quantity",
    "Symbol",
    "Timeframe",
    # Canonical models
    "FundingRate",
    "Liquidation",
    "OHLCV",
    "OpenInterest",
    "OrderBook",
    "OrderBookLevel",
    "Ticker",
    "Trade",
]
