"""Tests for StrategyValidator."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.strategy.base import Signal, SignalConfidence, StrategyMeta, TradingDecision
from crypto_trader.application.strategy.validator import (
    StrategyValidationError,
    StrategyValidator,
)


@pytest.fixture
def valid_signal() -> Signal:
    return Signal(
        strategy="test_strat",
        strategy_version="1.0",
        exchange="toobit",
        symbol="BTC/USDT",
        timeframe="1m",
        decision=TradingDecision.ENTRY_LONG,
        confidence=SignalConfidence.HIGH,
        price=Decimal("50000"),
    )


@pytest.fixture
def validator() -> StrategyValidator:
    return StrategyValidator()


class TestStrategyValidator:
    def test_valid_signal_passes(self, validator: StrategyValidator, valid_signal: Signal) -> None:
        result = validator.validate_signal(valid_signal)
        assert result is valid_signal

    def test_missing_strategy_name(self, validator: StrategyValidator) -> None:
        signal = Signal(
            strategy="", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        with pytest.raises(StrategyValidationError, match="missing strategy name"):
            validator.validate_signal(signal)

    def test_missing_symbol(self, validator: StrategyValidator) -> None:
        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        with pytest.raises(StrategyValidationError, match="missing symbol"):
            validator.validate_signal(signal)

    def test_missing_exchange(self, validator: StrategyValidator) -> None:
        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        with pytest.raises(StrategyValidationError, match="missing exchange"):
            validator.validate_signal(signal)

    def test_invalid_decision_string(self, validator: StrategyValidator) -> None:
        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision="INVALID",  # type: ignore[arg-type]
        )
        with pytest.raises(StrategyValidationError, match="Invalid decision"):
            validator.validate_signal(signal)

    def test_confidence_below_minimum(self, valid_signal: Signal) -> None:
        strict = StrategyValidator(min_confidence=SignalConfidence.HIGH)
        low_signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.LOW,
        )
        with pytest.raises(StrategyValidationError, match="below minimum"):
            strict.validate_signal(low_signal)

    def test_confidence_meets_minimum(self, valid_signal: Signal) -> None:
        strict = StrategyValidator(min_confidence=SignalConfidence.LOW)
        result = strict.validate_signal(valid_signal)
        assert result is valid_signal

    def test_confidence_neutral_below_medium(self) -> None:
        validator = StrategyValidator(min_confidence=SignalConfidence.MEDIUM)
        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
            confidence=SignalConfidence.NEUTRAL,
        )
        with pytest.raises(StrategyValidationError, match="below minimum"):
            validator.validate_signal(signal)

    def test_default_min_confidence_is_low(self) -> None:
        validator = StrategyValidator()
        assert validator._min_confidence == SignalConfidence.LOW

    def test_confidence_low_passes_with_default(self, valid_signal: Signal) -> None:
        validator = StrategyValidator()
        # HIGH passes with min LOW
        assert validator.validate_signal(valid_signal) is valid_signal

    def test_validate_strategy_meta_valid(self, validator: StrategyValidator) -> None:
        meta = StrategyMeta(name="test_strat")
        validator.validate_strategy_meta(meta)  # Should not raise

    def test_validate_strategy_meta_empty_name(self, validator: StrategyValidator) -> None:
        meta = StrategyMeta(name="")
        with pytest.raises(StrategyValidationError, match="must have a name"):
            validator.validate_strategy_meta(meta)

    def test_happy_path_all_fields(self, validator: StrategyValidator) -> None:
        signal = Signal(
            strategy="golden_cross",
            strategy_version="2.0.0",
            exchange="binance",
            symbol="ETH/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_SHORT,
            confidence=SignalConfidence.MEDIUM,
            price=Decimal("3000"),
            quantity=Decimal("0.5"),
            reason="test signal",
        )
        result = validator.validate_signal(signal)
        assert result is signal
