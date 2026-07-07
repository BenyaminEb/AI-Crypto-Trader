"""Max open positions risk model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class MaxOpenPositionsRisk(BaseRiskModel):
    name: str = "max_open_positions"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if profile.open_position_count >= limits.max_open_positions:
            return RiskDecision.REJECTED, f"Open positions {profile.open_position_count} >= limit {limits.max_open_positions}", {}
        return RiskDecision.APPROVED, None, {}
