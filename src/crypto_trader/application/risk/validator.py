"""RiskValidator — runs all risk models against a signal."""
from __future__ import annotations

from typing import Any

from crypto_trader.application.risk.base import (
    BaseRiskModel,
    RiskDecision,
    RiskLimits,
    RiskProfile,
)


class RiskValidator:
    """Runs multiple risk models against a signal.

    All must approve. First rejection stops evaluation.
    """

    def __init__(self) -> None:
        self._models: list[BaseRiskModel] = []

    def add_model(self, model: BaseRiskModel) -> None:
        self._models.append(model)

    def add_models(self, models: list[BaseRiskModel]) -> None:
        self._models.extend(models)

    @property
    def models(self) -> list[BaseRiskModel]:
        return list(self._models)

    async def validate(
        self,
        signal: Any,
        profile: RiskProfile,
        limits: RiskLimits,
    ) -> tuple[RiskDecision, str | None]:
        """Run all risk models. Returns first rejection or approval."""
        for model in self._models:
            decision, reason, _ = await model.evaluate(signal, profile, limits)
            if decision != RiskDecision.APPROVED:
                return decision, reason or f"Rejected by {model.name}"
        return RiskDecision.APPROVED, None
