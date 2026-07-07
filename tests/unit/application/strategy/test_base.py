"""Tests for strategy base: Signal, SignalConfidence, TradingDecision, StrategyMeta, BaseStrategy."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
    SignalConfidence,
    StrategyMeta,
    TradingDecision,
)


class TestTradingDecision:
    def test_enum_values(self) -> None:
        assert TradingDecision.ENTRY_LONG.value == "ENTRY_LONG"
        assert TradingDecision.ENTRY_SHORT.value == "ENTRY_SHORT"
        assert TradingDecision.EXIT_LONG.value == "EXIT_LONG"
        assert TradingDecision.EXIT_SHORT.value == "EXIT_SHORT"
        assert TradingDecision.HOLD.value == "HOLD"

    def test_enum_membership(self) -> None:
        assert "ENTRY_LONG" in {e.value for e in TradingDecision}
        assert "HOLD" in {e.value for e in TradingDecision}

    def test_enum_unique(self) -> None:
        values = [e.value for e in TradingDecision]
        assert len(values) == len(set(values))


class TestSignalConfidence:
    def test_enum_values(self) -> None:
        assert SignalConfidence.HIGH.value == "HIGH"
        assert SignalConfidence.MEDIUM.value == "MEDIUM"
        assert SignalConfidence.LOW.value == "LOW"
        assert SignalConfidence.NEUTRAL.value == "NEUTRAL"

    def test_enum_unique(self) -> None:
        values = [e.value for e in SignalConfidence]
        assert len(values) == len(set(values))


class TestStrategyMeta:
    def test_default_values(self) -> None:
        meta = StrategyMeta(name="test")
        assert meta.name == "test"
        assert meta.version == "1.0.0"
        assert meta.description == ""
        assert meta.category == "custom"
        assert meta.min_data_periods == 0
        assert meta.supports_long is True
        assert meta.supports_short is True
        assert meta.multi_timeframe is False
        assert meta.tags == ()

    def test_full_construction(self) -> None:
        meta = StrategyMeta(
            name="ema_cross",
            version="2.0.0",
            description="EMA Crossover",
            category="trend_following",
            min_data_periods=21,
            supports_long=True,
            supports_short=True,
            multi_timeframe=False,
            tags=("trend", "ema"),
        )
        assert meta.name == "ema_cross"
        assert meta.tags == ("trend", "ema")

    def test_frozen(self) -> None:
        meta = StrategyMeta(name="test")
        with pytest.raises(Exception):
            meta.name = "changed"  # type: ignore[misc]


class TestSignal:
    def test_minimal_signal(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        assert signal.strategy == "test"
        assert signal.confidence == SignalConfidence.NEUTRAL
        assert signal.price is None
        assert signal.quantity is None
        assert signal.reason == ""
        assert signal.indicator_values == {}
        assert isinstance(signal.timestamp, datetime)

    def test_full_signal(self) -> None:
        ts = datetime(2025, 1, 1, tzinfo=timezone.utc)
        signal = Signal(
            strategy="ema_cross",
            strategy_version="1.0.0",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("50000"),
            quantity=Decimal("1.0"),
            reason="Fast EMA crossed above Slow EMA",
            indicator_values={"fast_ema": Decimal("50100"), "slow_ema": Decimal("49900")},
            timestamp=ts,
        )
        assert signal.decision == TradingDecision.ENTRY_LONG
        assert signal.price == Decimal("50000")

    def test_to_dict(self) -> None:
        signal = Signal(
            strategy="ema_cross",
            strategy_version="1.0.0",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("50000"),
            reason="bullish",
        )
        d = signal.to_dict()
        assert d["strategy"] == "ema_cross"
        assert d["decision"] == "ENTRY_LONG"
        assert d["confidence"] == "HIGH"
        assert d["price"] == "50000"
        assert d["reason"] == "bullish"
        # Not included in to_dict
        assert "quantity" not in d
        assert "indicator_values" not in d

    def test_to_dict_no_price(self) -> None:
        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        d = signal.to_dict()
        assert d["price"] is None

    def test_frozen(self) -> None:
        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )
        with pytest.raises(Exception):
            signal.strategy = "changed"  # type: ignore[misc]


class TestBaseStrategy:
    def test_abstract_cannot_instantiate(self) -> None:
        with pytest.raises(TypeError):
            BaseStrategy()  # type: ignore[abstract]

    def test_concrete_strategy(self) -> None:
        """Simple concrete strategy to verify interface."""

        class DummyStrategy(BaseStrategy):
            @property
            def meta(self) -> StrategyMeta:
                return StrategyMeta(name="dummy", version="1.0")

            async def evaluate(self, ctx: Any) -> Signal:
                return Signal(
                    strategy="dummy", strategy_version="1.0",
                    exchange="test", symbol="BTC/USDT", timeframe="1m",
                    decision=TradingDecision.HOLD,
                )

        s = DummyStrategy()
        assert s.meta.name == "dummy"
        assert "dummy(v1.0)" == repr(s)
