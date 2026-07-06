"""Market Data Collector.

The collector is responsible for:

- Scheduling market data requests
- Calling Exchange Clients
- Passing payloads to Normalizers
- Producing Canonical Models
- Managing polling lifecycle

The collector is NOT responsible for:

- Trading
- Strategy
- Risk
- AI
- Database / Redis
- Event Bus

Every collector accepts a normaliser (strategy pattern) so that
the same scheduling infrastructure works for any data type.
"""

from __future__ import annotations

from crypto_trader.application.market.collector.collector import MarketDataCollector
from crypto_trader.application.market.collector.config import CollectorConfig
from crypto_trader.application.market.collector.health import CollectorHealth
from crypto_trader.application.market.collector.manager import CollectorManager
from crypto_trader.application.market.collector.normalizer import DataNormalizer
from crypto_trader.application.market.collector.scheduler import CollectorScheduler
from crypto_trader.application.market.collector.worker import CollectorWorker

__all__ = [
    "CollectorConfig",
    "CollectorHealth",
    "CollectorManager",
    "CollectorScheduler",
    "CollectorWorker",
    "DataNormalizer",
    "MarketDataCollector",
]
