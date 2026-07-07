"""Kelly Criterion position sizing risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile
from crypto_trader.application.risk.calculator import RiskCalculator


@dataclass
class KellyPositionSizing(BaseRiskModel):
    """Calculate position size using Kelly Criterion."""
    name: str = "kelly_sizing"
    win_rate: Decimal = Decimal("0.5")
    avg_win: Decimal = Decimal("100")
    avg_loss: Decimal = Decimal("100")
    fraction: Decimal = Decimal("0.25")

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        qty = RiskCalculator.position_size_kelly(
            self.win_rate, self.avg_win, self.avg_loss,
            profile.total_equity, self.fraction,
        )
        return RiskDecision.MODIFIED, f"Sized by Kelly: {qty}", {"quantity": str(qty)}
