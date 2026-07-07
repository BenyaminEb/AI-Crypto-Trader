"""Daily returns metric."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)
from crypto_trader.application.portfolio.performance import PnLCalculator


@dataclass
class DailyReturnsMetric(BasePortfolioMetric):
    name: str = "daily_returns"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> list[str]:
        if not history:
            return []
        prev = history[-1].total_equity
        ret = PnLCalculator.daily_return(snapshot.total_equity, prev)
        return [str(ret)]
