"""Total equity metric."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class TotalEquityMetric(BasePortfolioMetric):
    name: str = "total_equity"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        return str(snapshot.total_equity)
