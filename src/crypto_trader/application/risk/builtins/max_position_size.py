"""Max position size risk model."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class MaxPositionSizeRisk(BaseRiskModel):
    name: str = "max_position_size"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if signal.quantity is None:
            return RiskDecision.APPROVED, None, {}
        notional = signal.quantity * (signal.price or Decimal("0"))
        if notional > limits.max_position_size:
            return RiskDecision.REJECTED, f"Position size {notional} exceeds limit {limits.max_position_size}", {"limit": str(limits.max_position_size)}
        return RiskDecision.APPROVED, None, {}
