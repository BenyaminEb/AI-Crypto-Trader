"""Exchange plugin system.

Provides the base adapter, type definitions, and data classes
for all exchange integrations. Every exchange adapter must
extend BaseExchangeAdapter and implement all abstract methods.
"""

from __future__ import annotations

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
from crypto_trader.infrastructure.exchange.registry import (
    ExchangeFactory,
    ExchangeRegistry,
    PluginLoader,
)

__all__ = [
    "BaseExchangeAdapter",
    "ExchangeBalance",
    "ExchangeCandle",
    "ExchangeMarket",
    "ExchangeOpenOrder",
    "ExchangeOrderBook",
    "ExchangeOrderRequest",
    "ExchangeOrderResponse",
    "ExchangePosition",
    "ExchangeTicker",
    "ExchangeTrade",
    "ExchangeFactory",
    "ExchangeRegistry",
    "PluginLoader",
]
