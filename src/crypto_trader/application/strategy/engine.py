"""StrategyEngine — central strategy orchestration.

Coordinates registry, factory, executors.
Publishes SignalGenerated events via callback.
"""
from __future__ import annotations

from typing import Any, Callable

from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.strategy.base import BaseStrategy, Signal
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.executor import StrategyExecutor
from crypto_trader.application.strategy.registry import (
    StrategyFactory,
    StrategyRegistry,
    get_strategy_registry,
)
from crypto_trader.application.strategy.validator import (
    StrategyValidationError,
    StrategyValidator,
)
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)


class StrategyEngine:
    """Central strategy orchestration.

    Wires registry, factory, indicator engine, and market data.
    Produces signals — never executes orders.
    """

    def __init__(
        self,
        indicator_engine: IndicatorEngine,
        market_data: MarketDataService,
        registry: StrategyRegistry | None = None,
        factory: StrategyFactory | None = None,
        validator: StrategyValidator | None = None,
    ) -> None:
        self._indicator_engine = indicator_engine
        self._market_data = market_data
        self._registry = registry or get_strategy_registry()
        self._factory = factory or StrategyFactory(self._registry)
        self._validator = validator or StrategyValidator()
        self._signal_callbacks: list[Callable[[Signal], None]] = []

    @property
    def registry(self) -> StrategyRegistry:
        return self._registry

    @property
    def factory(self) -> StrategyFactory:
        return self._factory

    def on_signal(self, callback: Callable[[Signal], None]) -> None:
        """Register callback for every generated signal."""
        self._signal_callbacks.append(callback)

    def register_strategy(self, strategy_cls: type[BaseStrategy]) -> None:
        dummy = strategy_cls()
        self._registry.register(dummy.meta.name, strategy_cls)

    def list_strategies(self) -> list[str]:
        return self._registry.list()

    async def evaluate(
        self,
        strategy_name: str,
        ctx: StrategyContext,
    ) -> Signal:
        """Evaluate a single strategy by name.

        Runs indicator calculations first, then strategy.
        """
        # Pre-compute indicators if any are needed
        if ctx.indicators:
            for name, result in ctx.indicators.items():
                ctx.indicators[name] = result

        strategy = self._factory.create(strategy_name)
        executor = StrategyExecutor(strategy, self._validator)
        signal = await executor.execute(ctx)

        for cb in self._signal_callbacks:
            try:
                cb(signal)
            except Exception:
                pass

        return signal

    async def evaluate_many(
        self,
        strategy_names: list[str],
        ctx: StrategyContext,
    ) -> list[Signal]:
        """Evaluate multiple strategies against the same context."""
        signals: list[Signal] = []
        for name in strategy_names:
            signal = await self.evaluate(name, ctx)
            signals.append(signal)
        return signals

    async def evaluate_with_indicators(
        self,
        strategy_name: str,
        ctx: StrategyContext,
        indicator_names: list[str] | None = None,
    ) -> Signal:
        """Evaluate a strategy, auto-calculating required indicators."""
        if indicator_names:
            for name in indicator_names:
                ind_ctx = self._make_indicator_context(ctx)
                result = await self._indicator_engine.calculate(name, ind_ctx)
                ctx.indicators[name] = result

        return await self.evaluate(strategy_name, ctx)

    def _make_indicator_context(self, ctx: StrategyContext) -> Any:
        """Convert strategy context to indicator context."""
        from crypto_trader.application.indicators.base import IndicatorContext
        return IndicatorContext(
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            ohlcv=ctx.ohlcv,
            ticker=ctx.ticker,
        )
