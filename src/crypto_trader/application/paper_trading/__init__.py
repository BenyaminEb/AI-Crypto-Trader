"""Paper Trading Core — Phase 3.8.

Simulated trading engine that uses MarketDataService for market data.
No real exchange connectivity. Designed for backtesting and paper trading.
"""
from __future__ import annotations

from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperExecutionReport,
    PaperOrder,
    PaperTrade,
)
from crypto_trader.application.paper_trading.events import (
    PaperOrderPlaced,
    PaperOrderFilled,
    PaperOrderCancelled,
    PaperOrderRejected,
    PaperOrderExpired,
    PaperPositionOpened,
    PaperPositionClosed,
    PaperSettlement,
)
from crypto_trader.application.paper_trading.execution import (
    ExecutionSimulator,
)
from crypto_trader.application.paper_trading.portfolio import (
    PortfolioTracker,
    PnLSnapshot,
)
from crypto_trader.application.paper_trading.position_manager import (
    PaperPositionManager,
    PaperPosition,
)
from crypto_trader.application.paper_trading.order_simulator import (
    OrderSimulator,
    OrderValidationError,
)
from crypto_trader.application.paper_trading.commission import (
    FixedRateFeeModel,
    ZeroFeeModel,
    default_fee_model,
)
from crypto_trader.application.paper_trading.slippage import (
    FixedSlippageModel,
    OrderBookSlippageModel,
    ZeroSlippageModel,
    default_slippage_model,
)
from crypto_trader.application.paper_trading.engine import (
    PaperTradingEngine,
)

__all__ = [
    "PaperAccount",
    "PaperExecutionReport",
    "PaperOrder",
    "PaperTrade",
    "PaperOrderPlaced",
    "PaperOrderFilled",
    "PaperOrderCancelled",
    "PaperOrderRejected",
    "PaperOrderExpired",
    "PaperPositionOpened",
    "PaperPositionClosed",
    "PaperSettlement",
    "ExecutionSimulator",
    "PortfolioTracker",
    "PnLSnapshot",
    "PaperPositionManager",
    "PaperPosition",
    "OrderSimulator",
    "OrderValidationError",
    "FixedRateFeeModel",
    "ZeroFeeModel",
    "default_fee_model",
    "FixedSlippageModel",
    "OrderBookSlippageModel",
    "ZeroSlippageModel",
    "default_slippage_model",
    "PaperTradingEngine",
]
