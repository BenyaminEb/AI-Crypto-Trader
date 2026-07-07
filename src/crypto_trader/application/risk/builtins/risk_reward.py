"""Risk/Reward ratio validation risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile
from crypto_trader.application.risk.calculator import RiskCalculator


@dataclass
class RiskRewardValidator(BaseRiskModel):
    """Ensure signal meets minimum risk/reward ratio."""
    name: str = "risk_reward"
    stop_loss: Decimal = Decimal("0")
    take_profit: Decimal = Decimal("0")

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if self.stop_loss <= Decimal("0") or self.take_profit <= Decimal("0") or not signal.price:
            return RiskDecision.APPROVED, None, {}
        rr = RiskCalculator.risk_reward_ratio(signal.price, self.stop_loss, self.take_profit)
        if rr < limits.min_risk_reward_ratio:
            return RiskDecision.REJECTED, f"Risk/reward {rr} below minimum {limits.min_risk_reward_ratio}", {"rr": str(rr)}
        return RiskDecision.APPROVED, None, {}
