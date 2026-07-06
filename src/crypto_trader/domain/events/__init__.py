"""Domain events package.

Re-exports all domain events from each bounded context
for convenience when importing across contexts.
"""

from crypto_trader.domain.market.events import (
    PriceUpdated,
    OrderBookUpdated,
    NewCandlestick,
    SymbolAdded,
    SymbolStatusChanged,
)
from crypto_trader.domain.trading.events import (
    OrderPlaced,
    OrderFilled,
    OrderCancelled,
    OrderRejected,
    PositionOpened,
    PositionClosed,
    PositionUpdated,
    StrategyStarted,
    StrategyStopped,
    TradeExecuted,
)
from crypto_trader.domain.portfolio.events import (
    BalanceUpdated,
    PortfolioRebalanced,
    RiskThresholdBreached,
    DailyPnLCalculated,
)
from crypto_trader.domain.account.events import (
    ApiKeyCreated,
    ApiKeyRevoked,
    ConnectionEstablished,
    ConnectionLost,
    UserSettingsUpdated,
)

__all__ = [
    # Market events
    "PriceUpdated",
    "OrderBookUpdated",
    "NewCandlestick",
    "SymbolAdded",
    "SymbolStatusChanged",
    # Trading events
    "OrderPlaced",
    "OrderFilled",
    "OrderCancelled",
    "OrderRejected",
    "PositionOpened",
    "PositionClosed",
    "PositionUpdated",
    "StrategyStarted",
    "StrategyStopped",
    "TradeExecuted",
    # Portfolio events
    "BalanceUpdated",
    "PortfolioRebalanced",
    "RiskThresholdBreached",
    "DailyPnLCalculated",
    # Account events
    "ApiKeyCreated",
    "ApiKeyRevoked",
    "ConnectionEstablished",
    "ConnectionLost",
    "UserSettingsUpdated",
]
