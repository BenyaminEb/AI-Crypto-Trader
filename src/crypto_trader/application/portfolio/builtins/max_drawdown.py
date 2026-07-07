"""Max drawdown metric."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)
from crypto_trader.application.portfolio.performance import PerformanceTracker


@dataclass
class MaxDrawdownMetric(BasePortfolioMetric):
    name: str = "max_drawdown"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        tracker = PerformanceTracker()
        for h in history:
            tracker.record_equity(h.total_equity)
        return str(tracker.max_drawdown())
