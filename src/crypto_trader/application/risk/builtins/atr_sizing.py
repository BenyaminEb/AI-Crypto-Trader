"""ATR-based position sizing risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile
from crypto_trader.application.risk.calculator import RiskCalculator


@dataclass
class AtrPositionSizing(BaseRiskModel):
    """Calculate position size based on ATR risk."""
    name: str = "atr_sizing"
    risk_percent: Decimal = Decimal("1")
    atr_value: Decimal = Decimal("0")

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if self.atr_value <= Decimal("0"):
            return RiskDecision.APPROVED, None, {}
        qty = RiskCalculator.position_size_atr(
            profile.total_equity, self.atr_value, self.risk_percent,
            signal.price or Decimal("0"),
        )
        return RiskDecision.MODIFIED, f"Sized by ATR: {qty}", {"quantity": str(qty)}
