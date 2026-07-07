"""Forward Testing Engine — Phase 5.5.

Run strategies on live market data through PaperTradingEngine,
compare expected vs executed trades, and produce ForwardTestResult.
"""
from __future__ import annotations

from crypto_trader.application.forward_testing.base import (
    ForwardSession,
    ForwardTestConfig,
    ForwardTestResult,
    ForwardTradeComparison,
)
from crypto_trader.application.forward_testing.engine import ForwardTestingEngine
from crypto_trader.application.forward_testing.validator import ForwardValidator

__all__ = [
    "ForwardTestConfig",
    "ForwardTradeComparison",
    "ForwardTestResult",
    "ForwardSession",
    "ForwardValidator",
    "ForwardTestingEngine",
]
