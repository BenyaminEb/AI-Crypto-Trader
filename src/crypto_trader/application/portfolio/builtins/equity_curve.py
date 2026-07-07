"""Equity curve metric."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class EquityCurveMetric(BasePortfolioMetric):
    name: str = "equity_curve"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> list[str]:
        return [str(h.total_equity) for h in history] + [str(snapshot.total_equity)]
