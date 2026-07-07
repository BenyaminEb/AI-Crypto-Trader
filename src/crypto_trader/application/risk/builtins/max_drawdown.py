"""Max drawdown risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class MaxDrawdownRisk(BaseRiskModel):
    name: str = "max_drawdown"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        if profile.current_drawdown_percent >= limits.max_drawdown_percent:
            return RiskDecision.REJECTED, f"Drawdown {profile.current_drawdown_percent}% exceeds limit {limits.max_drawdown_percent}%", {}
        return RiskDecision.APPROVED, None, {}
