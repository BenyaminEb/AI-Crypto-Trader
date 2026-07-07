"""Max daily loss risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class MaxDailyLossRisk(BaseRiskModel):
    name: str = "max_daily_loss"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if profile.daily_loss >= limits.max_daily_loss:
            return RiskDecision.REJECTED, f"Daily loss {profile.daily_loss} exceeds limit {limits.max_daily_loss}", {}
        return RiskDecision.APPROVED, None, {}
