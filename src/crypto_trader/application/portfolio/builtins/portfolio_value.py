"""Portfolio value metric."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class PortfolioValueMetric(BasePortfolioMetric):
    name: str = "portfolio_value"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        return str(snapshot.total_equity)
