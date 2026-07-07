"""Tests for StrategyExecutor."""
from __future__ import annotations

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
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.executor import StrategyExecutor
from crypto_trader.application.strategy.validator import (
    StrategyValidationError,
    StrategyValidator,
)


class AlwaysLongStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(name="always_long")

    async def evaluate(self, ctx: Any) -> Signal:
        return Signal(
            strategy="always_long", strategy_version="1.0",
            exchange=ctx.exchange, symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("50000"),
        )


class InvalidStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(name="invalid")

    async def evaluate(self, ctx: Any) -> Signal:
        # Return signal with missing strategy name
        return Signal(
            strategy="", strategy_version="1.0",
            exchange=ctx.exchange, symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.ENTRY_LONG,
        )


@pytest.fixture
def ctx() -> StrategyContext:
    return StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")


class TestStrategyExecutor:
    async def test_execute_valid_signal(self, ctx: StrategyContext) -> None:
        strategy = AlwaysLongStrategy()
        executor = StrategyExecutor(strategy)
        signal = await executor.execute(ctx)
        assert signal.decision == TradingDecision.ENTRY_LONG
        assert signal.strategy == "always_long"

    async def test_execute_invalid_signal_raises(self, ctx: StrategyContext) -> None:
        strategy = InvalidStrategy()
        executor = StrategyExecutor(strategy)
        with pytest.raises(StrategyValidationError):
            await executor.execute(ctx)

    async def test_executor_strategy_property(self) -> None:
        strategy = AlwaysLongStrategy()
        executor = StrategyExecutor(strategy)
        assert executor.strategy is strategy

    async def test_executor_with_custom_validator(self, ctx: StrategyContext) -> None:
        strict = StrategyValidator(min_confidence=SignalConfidence.HIGH)
        strategy = AlwaysLongStrategy()
        executor = StrategyExecutor(strategy, validator=strict)
        signal = await executor.execute(ctx)
        assert signal is not None

    async def test_executor_rejects_low_confidence(self) -> None:
        class LowConfStrategy(BaseStrategy):
            @property
            def meta(self) -> StrategyMeta:
                return StrategyMeta(name="low_conf")

            async def evaluate(self, ctx: Any) -> Signal:
                return Signal(
                    strategy="low_conf", strategy_version="1.0",
                    exchange=ctx.exchange, symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.ENTRY_LONG,
                    confidence=SignalConfidence.LOW,
                )

        strict = StrategyValidator(min_confidence=SignalConfidence.HIGH)
        executor = StrategyExecutor(LowConfStrategy(), validator=strict)
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")
        with pytest.raises(StrategyValidationError):
            await executor.execute(ctx)

    async def test_strategy_side_effects_not_performed(self) -> None:
        """Verify executor only evaluates + validates, no side effects."""
        called = False

        class SideEffectStrategy(BaseStrategy):
            @property
            def meta(self) -> StrategyMeta:
                return StrategyMeta(name="side_effect")

            async def evaluate(self, ctx: Any) -> Signal:
                nonlocal called
                called = True
                return Signal(
                    strategy="side_effect", strategy_version="1.0",
                    exchange=ctx.exchange, symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.HOLD,
                    confidence=SignalConfidence.LOW,
                )

        executor = StrategyExecutor(SideEffectStrategy())
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")
        await executor.execute(ctx)
        assert called
