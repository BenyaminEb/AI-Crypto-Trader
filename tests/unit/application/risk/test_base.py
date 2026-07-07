"""Tests for risk base: RiskDecision, RiskLimits, RiskProfile, BaseRiskModel."""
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
from crypto_trader.application.strategy.base import (
    Signal,
    SignalConfidence,
    TradingDecision,
)


class TestRiskDecision:
    def test_enum_values(self) -> None:
        assert RiskDecision.APPROVED.value == "APPROVED"
        assert RiskDecision.REJECTED.value == "REJECTED"
        assert RiskDecision.MODIFIED.value == "MODIFIED"

    def test_enum_unique(self) -> None:
        values = [e.value for e in RiskDecision]
        assert len(values) == len(set(values))


class TestRiskLimits:
    def test_default_values(self) -> None:
        limits = RiskLimits()
        assert limits.max_position_size == Decimal("100000")
        assert limits.max_daily_loss == Decimal("5000")
        assert limits.max_drawdown_percent == Decimal("20")
        assert limits.max_exposure_percent == Decimal("80")
        assert limits.max_open_positions == 10
        assert limits.max_leverage == 5
        assert limits.max_position_per_symbol == Decimal("50000")
        assert limits.max_position_per_exchange == Decimal("200000")
        assert limits.min_risk_reward_ratio == Decimal("1.5")

    def test_custom_values(self) -> None:
        limits = RiskLimits(
            max_position_size=Decimal("50000"),
            max_daily_loss=Decimal("1000"),
            max_drawdown_percent=Decimal("15"),
        )
        assert limits.max_position_size == Decimal("50000")
        assert limits.max_daily_loss == Decimal("1000")
        assert limits.max_drawdown_percent == Decimal("15")

    def test_frozen(self) -> None:
        limits = RiskLimits()
        with pytest.raises(Exception):
            limits.max_position_size = Decimal("1")  # type: ignore[misc]


class TestRiskProfile:
    def test_default_values(self) -> None:
        profile = RiskProfile()
        assert profile.total_equity == Decimal("0")
        assert profile.daily_loss == Decimal("0")
        assert profile.current_drawdown_percent == Decimal("0")
        assert profile.current_exposure_percent == Decimal("0")
        assert profile.open_position_count == 0
        assert profile.current_leverage == 1
        assert profile.symbol_exposure == {}
        assert profile.exchange_exposure == {}
        assert profile.peak_equity == Decimal("0")

    def test_custom_values(self) -> None:
        profile = RiskProfile(
            total_equity=Decimal("100000"),
            daily_loss=Decimal("500"),
            current_drawdown_percent=Decimal("5"),
            current_exposure_percent=Decimal("50"),
            open_position_count=3,
            current_leverage=2,
            symbol_exposure={"BTC/USDT": Decimal("10000")},
            exchange_exposure={"toobit": Decimal("10000")},
            peak_equity=Decimal("110000"),
        )
        assert profile.total_equity == Decimal("100000")
        assert profile.symbol_exposure["BTC/USDT"] == Decimal("10000")

    def test_mutable(self) -> None:
        """RiskProfile is mutable (dataclass without frozen)."""
        profile = RiskProfile(total_equity=Decimal("1000"))
        profile.total_equity = Decimal("2000")
        assert profile.total_equity == Decimal("2000")


class TestBaseRiskModel:
    def test_abstract_cannot_instantiate(self) -> None:
        with pytest.raises(TypeError):
            BaseRiskModel()  # type: ignore[abstract]

    def test_concrete_model(self) -> None:
        class DummyRisk(BaseRiskModel):
            @property
            def name(self) -> str:
                return "dummy"

            async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
                return RiskDecision.APPROVED, None, {}

        model = DummyRisk()
        assert model.name == "dummy"
        assert "RiskModel(dummy)" == repr(model)
