"""Average win/loss metric."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class AvgWinLossMetric(BasePortfolioMetric):
    name: str = "avg_win_loss"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> dict[str, str]:
        wins = [h.realized_pnl for h in history if h.realized_pnl > Decimal("0")]
        losses = [h.realized_pnl for h in history if h.realized_pnl < Decimal("0")]
        avg_win = str(sum(wins) / Decimal(str(len(wins)))) if wins else "0"
        avg_loss = str(sum(losses) / Decimal(str(len(losses)))) if losses else "0"
        return {"avg_win": avg_win, "avg_loss": avg_loss}
