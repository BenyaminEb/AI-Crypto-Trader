"""Profit factor metric."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class ProfitFactorMetric(BasePortfolioMetric):
    name: str = "profit_factor"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        if snapshot.realized_pnl >= Decimal("0"):
            return "0.0"
        total_losses = sum(min(h.realized_pnl, Decimal("0")) for h in history)
        total_gains = sum(max(h.realized_pnl, Decimal("0")) for h in history)
        if abs(total_losses) <= Decimal("0"):
            return "999.0"
        return str((total_gains / abs(total_losses)).quantize(Decimal("0.01")))
