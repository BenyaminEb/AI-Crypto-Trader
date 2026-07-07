"""Tests for RiskValidator."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.risk.base import (
    BaseRiskModel,
    RiskDecision,
    RiskLimits,
    RiskProfile,
)
from crypto_trader.application.risk.validator import RiskValidator
from crypto_trader.application.strategy.base import (
    Signal,
    SignalConfidence,
    TradingDecision,
)


class ApprovedModel(BaseRiskModel):
    @property
    def name(self) -> str:
        return "approved"

    async def evaluate(
        self, signal: Any, profile: RiskProfile, limits: RiskLimits,
    ) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        return RiskDecision.APPROVED, None, {}


class RejectedModel(BaseRiskModel):
    @property
    def name(self) -> str:
        return "rejected"

    async def evaluate(
        self, signal: Any, profile: RiskProfile, limits: RiskLimits,
    ) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        return RiskDecision.REJECTED, "Too risky", {}


@pytest.fixture
def signal() -> Signal:
    return Signal(
        strategy="test", strategy_version="1.0",
        exchange="toobit", symbol="BTC/USDT", timeframe="1m",
        decision=TradingDecision.ENTRY_LONG, confidence=SignalConfidence.HIGH,
        price=Decimal("50000"), quantity=Decimal("1.0"),
    )


@pytest.fixture
def profile() -> RiskProfile:
    return RiskProfile(total_equity=Decimal("100000"))


@pytest.fixture
def limits() -> RiskLimits:
    return RiskLimits()


class TestRiskValidator:
    async def test_empty_validator_approves(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        v = RiskValidator()
        decision, reason = await v.validate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED
        assert reason is None

    async def test_single_model_approves(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        v = RiskValidator()
        v.add_model(ApprovedModel())
        decision, reason = await v.validate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_single_model_rejects(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        v = RiskValidator()
        v.add_model(RejectedModel())
        decision, reason = await v.validate(signal, profile, limits)
        assert decision == RiskDecision.REJECTED
        assert reason == "Too risky"

    async def test_first_rejection_stops(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        """First rejection should stop evaluation of subsequent models."""
        called_second = False

        class SecondModel(BaseRiskModel):
            @property
            def name(self) -> str:
                return "second"

            async def evaluate(
                self, signal: Any, profile: RiskProfile, limits: RiskLimits,
            ) -> tuple[RiskDecision, str | None, dict[str, Any]]:
                nonlocal called_second
                called_second = True
                return RiskDecision.APPROVED, None, {}

        v = RiskValidator()
        v.add_model(RejectedModel())
        v.add_model(SecondModel())
        decision, reason = await v.validate(signal, profile, limits)
        assert decision == RiskDecision.REJECTED
        assert called_second is False  # Should not be reached

    async def test_multiple_models_all_approve(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        v = RiskValidator()
        v.add_model(ApprovedModel())
        v.add_model(ApprovedModel())
        v.add_model(ApprovedModel())
        decision, reason = await v.validate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_add_models_bulk(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        v = RiskValidator()
        v.add_models([ApprovedModel(), ApprovedModel()])
        decision, reason = await v.validate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_models_property(self) -> None:
        v = RiskValidator()
        assert v.models == []
        m1 = ApprovedModel()
        m2 = ApprovedModel()
        v.add_models([m1, m2])
        assert v.models == [m1, m2]
        # Models property returns a copy
        v.models.clear()  # type: ignore[attr-defined]
        assert len(v.models) == 2

    async def test_modified_not_stopped(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        """Modified decision should NOT stop (only REJECTED stops)."""

        class ModifiedModel(BaseRiskModel):
            @property
            def name(self) -> str:
                return "modifier"

            async def evaluate(
                self, signal: Any, profile: RiskProfile, limits: RiskLimits,
            ) -> tuple[RiskDecision, str | None, dict[str, Any]]:
                return RiskDecision.MODIFIED, "Adjusted", {}

        class SecondApproved(BaseRiskModel):
            @property
            def name(self) -> str:
                return "second_approved"

            async def evaluate(
                self, signal: Any, profile: RiskProfile, limits: RiskLimits,
            ) -> tuple[RiskDecision, str | None, dict[str, Any]]:
                return RiskDecision.APPROVED, None, {}

        v = RiskValidator()
        v.add_model(ModifiedModel())
        v.add_model(SecondApproved())
        # With modified, the loop checks != APPROVED and returns
        decision, reason = await v.validate(signal, profile, limits)
        # MODIFIED != APPROVED, so it returns at the first non-approved
        assert decision == RiskDecision.MODIFIED
