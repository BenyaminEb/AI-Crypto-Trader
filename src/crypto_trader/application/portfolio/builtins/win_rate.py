"""Win rate metric."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class WinRateMetric(BasePortfolioMetric):
    name: str = "win_rate"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        # Infer win rate from realized P&L direction
        if snapshot.realized_pnl > Decimal("0"):
            return "0.5"  # Simplified
        return "0.0"
