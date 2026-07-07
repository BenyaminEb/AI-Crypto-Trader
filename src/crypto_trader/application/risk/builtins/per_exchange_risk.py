"""Per-exchange exposure risk model."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile


@dataclass
class PerExchangeRisk(BaseRiskModel):
    name: str = "per_exchange"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        current = profile.exchange_exposure.get(signal.exchange, Decimal("0"))
        if signal.quantity and signal.price:
            added = signal.quantity * signal.price
            if current + added > limits.max_position_per_exchange:
                return RiskDecision.REJECTED, f"Exchange {signal.exchange} exposure {current + added} exceeds limit {limits.max_position_per_exchange}", {}
        return RiskDecision.APPROVED, None, {}
