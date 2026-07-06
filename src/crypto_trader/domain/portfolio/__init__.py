"""Portfolio bounded context.

Responsible for:
- Portfolio and balance tracking
- Risk management and metrics
- P&L calculations
- Asset allocation
"""

from crypto_trader.domain.portfolio.entities import (
    Portfolio,
    PortfolioId,
    Balance,
    AssetHolding,
    RiskProfile,
    PnLSummary,
)
from crypto_trader.domain.portfolio.value_objects import (
    Currency,
    Money,
    RiskTier,
    AllocationType,
)
from crypto_trader.domain.portfolio.events import (
    BalanceUpdated,
    PortfolioRebalanced,
    RiskThresholdBreached,
    DailyPnLCalculated,
)
from crypto_trader.domain.portfolio.repository import PortfolioRepository

__all__ = [
    "Portfolio",
    "PortfolioId",
    "Balance",
    "AssetHolding",
    "RiskProfile",
    "PnLSummary",
    "Currency",
    "Money",
    "RiskTier",
    "AllocationType",
    "BalanceUpdated",
    "PortfolioRebalanced",
    "RiskThresholdBreached",
    "DailyPnLCalculated",
    "PortfolioRepository",
]
