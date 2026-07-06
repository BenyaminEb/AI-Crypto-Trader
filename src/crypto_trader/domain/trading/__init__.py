"""Trading bounded context.

Responsible for:
- Order lifecycle management
- Position tracking
- Trading strategy definitions
- Execution management
"""

from crypto_trader.domain.trading.entities import (
    Order,
    OrderId,
    Position,
    PositionId,
    Strategy,
    StrategyId,
    Trade,
    TradeId,
    ExecutionReport,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderType,
    OrderStatus,
    TimeInForce,
    PositionSide,
    PositionStatus,
    StrategyType,
    StrategyStatus,
)
from crypto_trader.domain.trading.events import (
    OrderPlaced,
    OrderCancelled,
    OrderFilled,
    OrderRejected,
    PositionOpened,
    PositionClosed,
    PositionUpdated,
    StrategyStarted,
    StrategyStopped,
    TradeExecuted,
)
from crypto_trader.domain.trading.repository import TradingRepository

__all__ = [
    "Order",
    "OrderId",
    "Position",
    "PositionId",
    "Strategy",
    "StrategyId",
    "Trade",
    "TradeId",
    "ExecutionReport",
    "OrderSide",
    "OrderType",
    "OrderStatus",
    "TimeInForce",
    "PositionSide",
    "PositionStatus",
    "StrategyType",
    "StrategyStatus",
    "OrderPlaced",
    "OrderCancelled",
    "OrderFilled",
    "OrderRejected",
    "PositionOpened",
    "PositionClosed",
    "PositionUpdated",
    "StrategyStarted",
    "StrategyStopped",
    "TradeExecuted",
    "TradingRepository",
]
