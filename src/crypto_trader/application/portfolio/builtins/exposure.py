"""Exposure metric."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)


@dataclass
class ExposureMetric(BasePortfolioMetric):
    name: str = "exposure"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        pos_value = sum(
            Decimal(str(p.get("current_price", "0"))) * Decimal(str(p.get("quantity", "0")))
            for p in snapshot.open_positions
        )
        return str(pos_value.quantize(Decimal("0.01")))
