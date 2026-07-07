"""Leverage limits risk model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class LeverageLimitsRisk(BaseRiskModel):
    name: str = "leverage_limits"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if profile.current_leverage > limits.max_leverage:
            return RiskDecision.REJECTED, f"Leverage {profile.current_leverage}x exceeds limit {limits.max_leverage}x", {}
        return RiskDecision.APPROVED, None, {}
