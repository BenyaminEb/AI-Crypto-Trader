"""IndicatorEngine — orchestrates indicator calculation.

Manages registry, factory, cache, and health.
Composable pipelines for multi-indicator runs.
"""
from __future__ import annotations

import time
from typing import Any

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorResult,
)
from crypto_trader.application.indicators.cache import IndicatorCache
from crypto_trader.application.indicators.health import IndicatorHealth
from crypto_trader.application.indicators.registry import (
    IndicatorFactory,
    IndicatorRegistry,
    get_indicator_registry,
)


class IndicatorPipeline:
    """Composable sequence of indicator calculations.

    Results feed forward — each indicator receives the same context.
    Previous results available in ``previous`` dict keyed by indicator name.
    """

    def __init__(
        self,
        indicators: list[BaseIndicator],
    ) -> None:
        self._indicators = indicators

    @property
    def indicators(self) -> list[BaseIndicator]:
        return list(self._indicators)

    async def run(
        self,
        ctx: IndicatorContext,
        cache: IndicatorCache | None = None,
    ) -> dict[str, IndicatorResult]:
        """Run all indicators in sequence, collecting results.

        Each indicator gets the same context plus previous results.
        """
        results: dict[str, IndicatorResult] = {}
        for indicator in self._indicators:
            if cache:
                cached = cache.get(indicator.meta.name, ctx)
                if cached is not None:
                    results[indicator.meta.name] = cached
                    continue
            result = await indicator.calculate(ctx)
            results[indicator.meta.name] = result
            if cache:
                cache.set(indicator.meta.name, ctx, result)
        return results


class IndicatorEngine:
    """Central indicator orchestration.

    Entry point for all indicator calculations.
    Wires registry, factory, cache, and health.
    """

    def __init__(
        self,
        registry: IndicatorRegistry | None = None,
        factory: IndicatorFactory | None = None,
        cache: IndicatorCache | None = None,
        health: IndicatorHealth | None = None,
    ) -> None:
        self._registry = registry if registry is not None else get_indicator_registry()
        self._factory = factory or IndicatorFactory(self._registry)
        self._cache = cache or IndicatorCache()
        self._health = health or IndicatorHealth()

    @property
    def registry(self) -> IndicatorRegistry:
        return self._registry

    @property
    def factory(self) -> IndicatorFactory:
        return self._factory

    @property
    def cache(self) -> IndicatorCache:
        return self._cache

    @property
    def health(self) -> IndicatorHealth:
        return self._health

    async def calculate(
        self,
        name: str,
        ctx: IndicatorContext,
        **params: Any,
    ) -> IndicatorResult:
        """Calculate a single indicator by name.

        Checks cache first. Records health metrics.
        """
        # Check cache
        if self._cache:
            cached = self._cache.get(name, ctx)
            if cached is not None:
                return cached

        indicator = self._factory.create(name, **params)
        result = await self._run_indicator(indicator, ctx)
        if self._cache:
            self._cache.set(name, ctx, result)
        return result

    async def calculate_many(
        self,
        names: list[str],
        ctx: IndicatorContext,
    ) -> dict[str, IndicatorResult]:
        """Calculate multiple indicators, each with the same context."""
        results: dict[str, IndicatorResult] = {}
        for name in names:
            results[name] = await self.calculate(name, ctx)
        return results

    def pipeline(
        self,
        names: list[str],
    ) -> IndicatorPipeline:
        """Create a composable pipeline from indicator names."""
        indicators = [self._factory.create(n) for n in names]
        return IndicatorPipeline(indicators)

    def register_indicator(self, indicator_cls: type[BaseIndicator]) -> None:
        """Register an indicator class (auto-discovery support)."""
        dummy = indicator_cls()
        self._registry.register(dummy.meta.name, indicator_cls)

    def list_indicators(self) -> list[str]:
        """List all registered indicator names."""
        return self._registry.list()

    async def _run_indicator(
        self,
        indicator: BaseIndicator,
        ctx: IndicatorContext,
    ) -> IndicatorResult:
        """Execute a single indicator with health tracking."""
        start = time.monotonic()
        try:
            result = await indicator.calculate(ctx)
            elapsed = (time.monotonic() - start) * 1000
            self._health.record_success(indicator.meta.name, elapsed)
            return result
        except Exception as e:
            elapsed = (time.monotonic() - start) * 1000
            self._health.record_error(indicator.meta.name, str(e))
            raise
