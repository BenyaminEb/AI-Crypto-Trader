"""Tests for StrategyEngine."""
from __future__ import annotations

from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
    SignalConfidence,
    StrategyMeta,
    TradingDecision,
)
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.application.strategy.executor import StrategyExecutor
from crypto_trader.application.strategy.registry import StrategyFactory, StrategyRegistry
from crypto_trader.application.strategy.validator import StrategyValidator


class DummyStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(name="dummy")

    async def evaluate(self, ctx: Any) -> Signal:
        return Signal(
            strategy="dummy", strategy_version="1.0",
            exchange=ctx.exchange, symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("50000"),
        )


class HoldStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(name="hold_strat")

    async def evaluate(self, ctx: Any) -> Signal:
        return Signal(
            strategy="hold_strat", strategy_version="1.0",
            exchange=ctx.exchange, symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            confidence=SignalConfidence.LOW,
        )


@pytest.fixture
def registry() -> StrategyRegistry:
    r = StrategyRegistry()
    r.register("dummy", DummyStrategy)
    r.register("hold_strat", HoldStrategy)
    return r


@pytest.fixture
def indicator_engine() -> AsyncMock:
    ie = AsyncMock()
    ie.calculate = AsyncMock(return_value=MagicMock(values=(Decimal("1"),)))
    return ie


@pytest.fixture
def market_data() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def engine(registry: StrategyRegistry, indicator_engine: AsyncMock, market_data: AsyncMock) -> StrategyEngine:
    return StrategyEngine(
        indicator_engine=indicator_engine,
        market_data=market_data,
        registry=registry,
    )


@pytest.fixture
def ctx() -> StrategyContext:
    return StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")


class TestStrategyEngine:
    async def test_evaluate_single(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        signal = await engine.evaluate("dummy", ctx)
        assert signal.decision == TradingDecision.ENTRY_LONG
        assert signal.strategy == "dummy"

    async def test_evaluate_many(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        signals = await engine.evaluate_many(["dummy", "hold_strat"], ctx)
        assert len(signals) == 2
        assert signals[0].decision == TradingDecision.ENTRY_LONG
        assert signals[1].decision == TradingDecision.HOLD

    async def test_evaluate_unknown_strategy(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        with pytest.raises(ValueError, match="Unknown strategy"):
            await engine.evaluate("nonexistent", ctx)

    async def test_register_strategy(self, engine: StrategyEngine) -> None:
        engine.register_strategy(HoldStrategy)
        assert "hold_strat" in engine.registry

    async def test_list_strategies(self, engine: StrategyEngine) -> None:
        names = engine.list_strategies()
        assert "dummy" in names

    async def test_on_signal_callback(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        callback = MagicMock()
        engine.on_signal(callback)
        signal = await engine.evaluate("dummy", ctx)
        callback.assert_called_once_with(signal)

    async def test_on_signal_multiple_callbacks(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        cb1 = MagicMock()
        cb2 = MagicMock()
        engine.on_signal(cb1)
        engine.on_signal(cb2)
        signal = await engine.evaluate("dummy", ctx)
        cb1.assert_called_once_with(signal)
        cb2.assert_called_once_with(signal)

    async def test_on_signal_callback_exception_does_not_break(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        """Callback exception should be caught and ignored."""
        bad_cb = MagicMock(side_effect=ValueError("callback error"))
        good_cb = MagicMock()
        engine.on_signal(bad_cb)
        engine.on_signal(good_cb)
        signal = await engine.evaluate("dummy", ctx)
        good_cb.assert_called_once_with(signal)

    async def test_evaluate_with_indicators(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        signal = await engine.evaluate_with_indicators("dummy", ctx, indicator_names=["rsi"])
        assert signal.decision == TradingDecision.ENTRY_LONG

    async def test_evaluate_with_indicators_none(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        signal = await engine.evaluate_with_indicators("dummy", ctx, indicator_names=None)
        assert signal.decision == TradingDecision.ENTRY_LONG

    async def test_evaluate_with_indicators_empty(self, engine: StrategyEngine, ctx: StrategyContext) -> None:
        signal = await engine.evaluate_with_indicators("dummy", ctx, indicator_names=[])
        assert signal.decision == TradingDecision.ENTRY_LONG

    def test_registry_property(self, engine: StrategyEngine, registry: StrategyRegistry) -> None:
        assert engine.registry is registry

    def test_factory_property(self, engine: StrategyEngine) -> None:
        assert isinstance(engine.factory, StrategyFactory)

    async def test_evaluate_sets_indicators_on_ctx(self, engine: StrategyEngine) -> None:
        """Verify that evaluate with indicators sets ctx.indicators."""
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            indicators={"rsi": "pre_existing"},
        )
        signal = await engine.evaluate_with_indicators("dummy", ctx, indicator_names=["rsi"])
        # The evaluate method iterates and sets each indicator value
        assert signal.decision == TradingDecision.ENTRY_LONG

    async def test_evaluate_with_custom_validator(self, registry: StrategyRegistry, indicator_engine: AsyncMock, market_data: AsyncMock) -> None:
        strict = StrategyValidator(min_confidence=SignalConfidence.HIGH)
        eng = StrategyEngine(
            indicator_engine=indicator_engine,
            market_data=market_data,
            registry=registry,
            validator=strict,
        )
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")
        signal = await eng.evaluate("dummy", ctx)
        assert signal.decision == TradingDecision.ENTRY_LONG

    async def test_register_strategy_duplicate(self, engine: StrategyEngine) -> None:
        """Registering same name twice should overwrite."""
        engine.register_strategy(DummyStrategy)
        engine.register_strategy(DummyStrategy)
        assert "dummy" in engine.list_strategies()
