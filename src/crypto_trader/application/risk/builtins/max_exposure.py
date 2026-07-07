"""Max exposure risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class MaxExposureRisk(BaseRiskModel):
    name: str = "max_exposure"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if profile.current_exposure_percent >= limits.max_exposure_percent:
            return RiskDecision.REJECTED, f"Exposure {profile.current_exposure_percent}% exceeds limit {limits.max_exposure_percent}%", {}
        return RiskDecision.APPROVED, None, {}
