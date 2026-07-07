"""Market Data Service Layer.

Single read API for all market data.
Nothing outside this layer may access
RedisRepository or PostgresRepository directly.

Components
----------
- MarketDataService — facade combining live + historical queries
- MarketSnapshot — aggregated market state for a symbol
- MarketQueryService — latest data from Redis
- MarketHistoryService — historical data from PostgreSQL
- MarketDataHealth — health of the data backends
"""
from __future__ import annotations

from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.market.service.market_snapshot import (
    MarketSnapshot,
)
from crypto_trader.application.market.service.market_query_service import (
    MarketQueryService,
)
from crypto_trader.application.market.service.market_history_service import (
    MarketHistoryService,
)
from crypto_trader.application.market.service.market_data_health import (
    MarketDataHealth,
)

__all__ = [
    "MarketDataService",
    "MarketSnapshot",
    "MarketQueryService",
    "MarketHistoryService",
    "MarketDataHealth",
]
