"""Fixed fractional position sizing risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile
from crypto_trader.application.risk.calculator import RiskCalculator


@dataclass
class FixedFractionalSizing(BaseRiskModel):
    """Calculate position size as fixed fraction of equity."""
    name: str = "fixed_fractional"
    risk_percent: Decimal = Decimal("2")
    stop_loss_price: Decimal = Decimal("0")

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if self.stop_loss_price <= Decimal("0") or not signal.price:
            return RiskDecision.APPROVED, None, {}
        qty = RiskCalculator.position_size_fixed_fractional(
            profile.total_equity, self.risk_percent,
            signal.price, self.stop_loss_price,
        )
        return RiskDecision.MODIFIED, f"Sized by fixed fractional: {qty}", {"quantity": str(qty)}
