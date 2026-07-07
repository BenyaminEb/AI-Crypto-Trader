"""Tests for all 12 built-in risk models."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.risk.base import RiskDecision, RiskLimits, RiskProfile
from crypto_trader.application.risk.builtins.atr_sizing import AtrPositionSizing
from crypto_trader.application.risk.builtins.fixed_fractional import FixedFractionalSizing
from crypto_trader.application.risk.builtins.kelly_sizing import KellyPositionSizing
from crypto_trader.application.risk.builtins.leverage_limits import LeverageLimitsRisk
from crypto_trader.application.risk.builtins.max_daily_loss import MaxDailyLossRisk
from crypto_trader.application.risk.builtins.max_drawdown import MaxDrawdownRisk
from crypto_trader.application.risk.builtins.max_exposure import MaxExposureRisk
from crypto_trader.application.risk.builtins.max_open_positions import MaxOpenPositionsRisk
from crypto_trader.application.risk.builtins.max_position_size import MaxPositionSizeRisk
from crypto_trader.application.risk.builtins.per_exchange_risk import PerExchangeRisk
from crypto_trader.application.risk.builtins.per_symbol_risk import PerSymbolRisk
from crypto_trader.application.risk.builtins.risk_reward import RiskRewardValidator
from crypto_trader.application.strategy.base import (
    Signal,
    SignalConfidence,
    TradingDecision,
)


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


# ── AtrPositionSizing ───────────────────────────────────────


class TestAtrPositionSizing:
    async def test_modifies_with_atr(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = AtrPositionSizing(atr_value=Decimal("1000"), risk_percent=Decimal("1"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.MODIFIED
        assert "Sized by ATR" in (reason or "")

    async def test_approves_when_atr_zero(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = AtrPositionSizing(atr_value=Decimal("0"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_approves_when_atr_negative(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = AtrPositionSizing(atr_value=Decimal("-1"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED


# ── FixedFractionalSizing ────────────────────────────────────


class TestFixedFractionalSizing:
    async def test_modifies_with_stop(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = FixedFractionalSizing(stop_loss_price=Decimal("49000"), risk_percent=Decimal("2"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.MODIFIED
        assert "fixed fractional" in (reason or "").lower()

    async def test_approves_when_stop_zero(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = FixedFractionalSizing(stop_loss_price=Decimal("0"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_approves_when_no_price(self, profile: RiskProfile, limits: RiskLimits) -> None:
        sig = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        model = FixedFractionalSizing(stop_loss_price=Decimal("48000"))
        decision, reason, meta = await model.evaluate(sig, profile, limits)
        assert decision == RiskDecision.APPROVED


# ── KellyPositionSizing ─────────────────────────────────────


class TestKellyPositionSizing:
    async def test_modifies(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = KellyPositionSizing(win_rate=Decimal("0.6"), avg_win=Decimal("200"), avg_loss=Decimal("100"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.MODIFIED
        assert "Kelly" in (reason or "")

    async def test_modifies_with_losing_record(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        """Negative Kelly should return zero quantity."""
        model = KellyPositionSizing(win_rate=Decimal("0.3"), avg_win=Decimal("100"), avg_loss=Decimal("200"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.MODIFIED
        # Kelly returns 0, so qty is 0
        assert "0" in (reason or "")

    async def test_default_params(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = KellyPositionSizing()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        # With default win_rate=0.5, avg_win=avg_loss=100, kelly=0
        assert decision == RiskDecision.MODIFIED
        assert "0" in (reason or "")


# ── LeverageLimitsRisk ──────────────────────────────────────


class TestLeverageLimitsRisk:
    async def test_approves_normal(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = LeverageLimitsRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_high_leverage(self, signal: Signal, limits: RiskLimits) -> None:
        model = LeverageLimitsRisk()
        high_profile = RiskProfile(current_leverage=10)
        decision, reason, meta = await model.evaluate(signal, high_profile, limits)
        assert decision == RiskDecision.REJECTED
        assert "Leverage" in (reason or "")

    async def test_at_limit_approves(self, signal: Signal, limits: RiskLimits) -> None:
        """Leverage exactly at max should approve (not >)."""
        model = LeverageLimitsRisk()
        at_limit = RiskProfile(current_leverage=5)
        decision, reason, meta = await model.evaluate(signal, at_limit, limits)
        assert decision == RiskDecision.APPROVED


# ── MaxDailyLossRisk ────────────────────────────────────────


class TestMaxDailyLossRisk:
    async def test_approves_below_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = MaxDailyLossRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_at_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxDailyLossRisk()
        at_limit = RiskProfile(daily_loss=Decimal("5000"))
        decision, reason, meta = await model.evaluate(signal, at_limit, limits)
        assert decision == RiskDecision.REJECTED
        assert "Daily loss" in (reason or "")

    async def test_rejects_above_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxDailyLossRisk()
        high_loss = RiskProfile(daily_loss=Decimal("6000"))
        decision, reason, meta = await model.evaluate(signal, high_loss, limits)
        assert decision == RiskDecision.REJECTED


# ── MaxDrawdownRisk ─────────────────────────────────────────


class TestMaxDrawdownRisk:
    async def test_approves_below_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = MaxDrawdownRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_at_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxDrawdownRisk()
        at_limit = RiskProfile(current_drawdown_percent=Decimal("20"))
        decision, reason, meta = await model.evaluate(signal, at_limit, limits)
        assert decision == RiskDecision.REJECTED

    async def test_rejects_above_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxDrawdownRisk()
        high_dd = RiskProfile(current_drawdown_percent=Decimal("25"))
        decision, reason, meta = await model.evaluate(signal, high_dd, limits)
        assert decision == RiskDecision.REJECTED


# ── MaxExposureRisk ─────────────────────────────────────────


class TestMaxExposureRisk:
    async def test_approves_below_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = MaxExposureRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_at_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxExposureRisk()
        at_limit = RiskProfile(current_exposure_percent=Decimal("80"))
        decision, reason, meta = await model.evaluate(signal, at_limit, limits)
        assert decision == RiskDecision.REJECTED

    async def test_rejects_above_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxExposureRisk()
        high_exp = RiskProfile(current_exposure_percent=Decimal("90"))
        decision, reason, meta = await model.evaluate(signal, high_exp, limits)
        assert decision == RiskDecision.REJECTED


# ── MaxOpenPositionsRisk ────────────────────────────────────


class TestMaxOpenPositionsRisk:
    async def test_approves_below_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = MaxOpenPositionsRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_at_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxOpenPositionsRisk()
        at_limit = RiskProfile(open_position_count=10)
        decision, reason, meta = await model.evaluate(signal, at_limit, limits)
        assert decision == RiskDecision.REJECTED

    async def test_rejects_above_limit(self, signal: Signal, limits: RiskLimits) -> None:
        model = MaxOpenPositionsRisk()
        maxed = RiskProfile(open_position_count=15)
        decision, reason, meta = await model.evaluate(signal, maxed, limits)
        assert decision == RiskDecision.REJECTED


# ── MaxPositionSizeRisk ─────────────────────────────────────


class TestMaxPositionSizeRisk:
    async def test_approves_within_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        """1.0 * 50000 = 50000 < 100000"""
        model = MaxPositionSizeRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_exceeds_limit(self, limits: RiskLimits) -> None:
        model = MaxPositionSizeRisk()
        big_signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("100000"), quantity=Decimal("2.0"),
        )
        # 2.0 * 100000 = 200000 > 100000
        decision, reason, meta = await model.evaluate(big_signal, RiskProfile(), limits)
        assert decision == RiskDecision.REJECTED
        assert "exceeds limit" in (reason or "")

    async def test_approves_no_quantity(self, profile: RiskProfile, limits: RiskLimits) -> None:
        model = MaxPositionSizeRisk()
        sig = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        decision, reason, meta = await model.evaluate(sig, profile, limits)
        assert decision == RiskDecision.APPROVED


# ── PerExchangeRisk ─────────────────────────────────────────


class TestPerExchangeRisk:
    async def test_approves_within_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = PerExchangeRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_exceeds_limit(self, limits: RiskLimits) -> None:
        model = PerExchangeRisk()
        profile = RiskProfile(
            exchange_exposure={"toobit": Decimal("190000")},
        )
        big_signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("50000"), quantity=Decimal("1.0"),
        )
        # current=190000 + 50000 = 240000 > 200000
        decision, reason, meta = await model.evaluate(big_signal, profile, limits)
        assert decision == RiskDecision.REJECTED

    async def test_approves_no_quantity(self, profile: RiskProfile, limits: RiskLimits) -> None:
        model = PerExchangeRisk()
        sig = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        decision, reason, meta = await model.evaluate(sig, profile, limits)
        assert decision == RiskDecision.APPROVED


# ── PerSymbolRisk ───────────────────────────────────────────


class TestPerSymbolRisk:
    async def test_approves_within_limit(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = PerSymbolRisk()
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_exceeds_limit(self, limits: RiskLimits) -> None:
        model = PerSymbolRisk()
        profile = RiskProfile(
            symbol_exposure={"BTC/USDT": Decimal("45000")},
        )
        big_signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("10000"), quantity=Decimal("1.0"),
        )
        # current=45000 + 10000 = 55000 > 50000
        decision, reason, meta = await model.evaluate(big_signal, profile, limits)
        assert decision == RiskDecision.REJECTED

    async def test_approves_no_quantity(self, profile: RiskProfile, limits: RiskLimits) -> None:
        model = PerSymbolRisk()
        sig = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        decision, reason, meta = await model.evaluate(sig, profile, limits)
        assert decision == RiskDecision.APPROVED


# ── RiskRewardValidator ─────────────────────────────────────


class TestRiskRewardValidator:
    async def test_approves_good_ratio(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = RiskRewardValidator(stop_loss=Decimal("49000"), take_profit=Decimal("55000"))
        # risk=1000, reward=5000, rr=5.0 > 1.5
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_rejects_poor_ratio(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = RiskRewardValidator(stop_loss=Decimal("45000"), take_profit=Decimal("51000"))
        # risk=5000, reward=1000, rr=0.2 < 1.5
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.REJECTED
        assert "below minimum" in (reason or "")

    async def test_approves_when_stop_zero(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = RiskRewardValidator(stop_loss=Decimal("0"), take_profit=Decimal("55000"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_approves_when_tp_zero(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        model = RiskRewardValidator(stop_loss=Decimal("49000"), take_profit=Decimal("0"))
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_approves_when_no_price(self, profile: RiskProfile, limits: RiskLimits) -> None:
        model = RiskRewardValidator(stop_loss=Decimal("49000"), take_profit=Decimal("55000"))
        sig = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        decision, reason, meta = await model.evaluate(sig, profile, limits)
        assert decision == RiskDecision.APPROVED

    async def test_at_limit_ratio_approves(self, signal: Signal, profile: RiskProfile, limits: RiskLimits) -> None:
        """Ratio exactly 1.5 should approve (not <)."""
        model = RiskRewardValidator(stop_loss=Decimal("40000"), take_profit=Decimal("65000"))
        # risk=10000, reward=15000, rr=1.5
        decision, reason, meta = await model.evaluate(signal, profile, limits)
        assert decision == RiskDecision.APPROVED


# ── Model name property tests ───────────────────────────────


class TestRiskModelNames:
    def test_atr_sizing_name(self) -> None:
        assert AtrPositionSizing().name == "atr_sizing"

    def test_fixed_fractional_name(self) -> None:
        assert FixedFractionalSizing().name == "fixed_fractional"

    def test_kelly_sizing_name(self) -> None:
        assert KellyPositionSizing().name == "kelly_sizing"

    def test_leverage_limits_name(self) -> None:
        assert LeverageLimitsRisk().name == "leverage_limits"

    def test_max_daily_loss_name(self) -> None:
        assert MaxDailyLossRisk().name == "max_daily_loss"

    def test_max_drawdown_name(self) -> None:
        assert MaxDrawdownRisk().name == "max_drawdown"

    def test_max_exposure_name(self) -> None:
        assert MaxExposureRisk().name == "max_exposure"

    def test_max_open_positions_name(self) -> None:
        assert MaxOpenPositionsRisk().name == "max_open_positions"

    def test_max_position_size_name(self) -> None:
        assert MaxPositionSizeRisk().name == "max_position_size"

    def test_per_exchange_name(self) -> None:
        assert PerExchangeRisk().name == "per_exchange"

    def test_per_symbol_name(self) -> None:
        assert PerSymbolRisk().name == "per_symbol"

    def test_risk_reward_name(self) -> None:
        assert RiskRewardValidator().name == "risk_reward"
