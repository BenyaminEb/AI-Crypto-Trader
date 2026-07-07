"""Tests for IndicatorEngine, IndicatorPipeline."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pytest
import pytest_asyncio

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.cache import IndicatorCache
from crypto_trader.application.indicators.engine import IndicatorEngine, IndicatorPipeline
from crypto_trader.application.indicators.health import IndicatorHealth
from crypto_trader.application.indicators.registry import IndicatorRegistry, IndicatorFactory


# ── stubs ────────────────────────────────────────────────────────


@dataclass
class PlusOneIndicator(BaseIndicator):
    """Adds 1 to close price."""

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(name="plus_one", min_periods=1)

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        vals = tuple(c + Decimal("1") for c in ctx.close_prices)
        return IndicatorResult(
            indicator="plus_one",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=vals,
        )


@dataclass
class DoubleIndicator(BaseIndicator):
    """Doubles close price."""

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(name="double", min_periods=1)

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        vals = tuple(c * Decimal("2") for c in ctx.close_prices)
        return IndicatorResult(
            indicator="double",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=vals,
        )


@dataclass
class ErrorIndicator(BaseIndicator):
    """Always raises."""

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(name="error_indicator")

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        msg = "intentional test error"
        raise ValueError(msg)


def make_ctx() -> IndicatorContext:
    from decimal import Decimal
    from crypto_trader.domain.market.models.models import OHLCV
    from crypto_trader.domain.market.models.value_objects import (
        ExchangeName,
        Price,
        Quantity,
        Symbol,
        Timeframe,
    )

    def bar(o, h, l, c, v):
        return OHLCV(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            timeframe=Timeframe("1m"),
            open=Price(Decimal(str(o))),
            high=Price(Decimal(str(h))),
            low=Price(Decimal(str(l))),
            close=Price(Decimal(str(c))),
            volume=Quantity(Decimal(str(v))),
        )

    ohlcv = tuple(bar(100, 105, 99, 102, 1000) for _ in range(10))
    return IndicatorContext(
        exchange="toobit",
        symbol="BTC/USDT",
        timeframe="1m",
        ohlcv=ohlcv,
    )


# ── IndicatorEngine ──────────────────────────────────────────────


class TestIndicatorEngine:
    def test_default_construction(self) -> None:
        engine = IndicatorEngine()
        assert isinstance(engine.registry, IndicatorRegistry)
        assert isinstance(engine.factory, IndicatorFactory)
        assert isinstance(engine.cache, IndicatorCache)
        assert isinstance(engine.health, IndicatorHealth)

    def test_custom_dependencies(self) -> None:
        reg = IndicatorRegistry()
        factory = IndicatorFactory(reg)
        cache = IndicatorCache(maxsize=10)
        health = IndicatorHealth()
        engine = IndicatorEngine(registry=reg, factory=factory, cache=cache, health=health)
        assert engine.registry is reg
        assert engine.factory is factory
        assert engine.cache is cache
        assert engine.health is health

    def test_properties(self) -> None:
        reg = IndicatorRegistry()
        factory = IndicatorFactory(reg)
        cache = IndicatorCache()
        health = IndicatorHealth()
        engine = IndicatorEngine(registry=reg, factory=factory, cache=cache, health=health)
        assert engine.registry is reg
        assert engine.factory is factory
        assert engine.cache is cache
        assert engine.health is health

    @pytest.mark.asyncio
    async def test_calculate(self) -> None:
        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        engine = IndicatorEngine(registry=reg)
        ctx = make_ctx()
        result = await engine.calculate("plus_one", ctx)
        assert result.indicator == "plus_one"
        assert len(result.values) == 10

    @pytest.mark.asyncio
    async def test_calculate_with_params(self) -> None:
        """Params passed through factory to indicator."""

        @dataclass
        class MultiplyIndicator(BaseIndicator):
            factor: Decimal = Decimal("1")

            @property
            def meta(self) -> IndicatorMeta:
                return IndicatorMeta(name="multiply")

            async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
                vals = tuple(c * self.factor for c in ctx.close_prices)
                return IndicatorResult(
                    indicator="multiply",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    values=vals,
                )

        reg = IndicatorRegistry()
        reg.register("multiply", MultiplyIndicator)
        engine = IndicatorEngine(registry=reg)
        ctx = make_ctx()
        result = await engine.calculate("multiply", ctx, factor=Decimal("3"))
        assert result.indicator == "multiply"
        assert result.values[0] == Decimal("306")  # 102 * 3

    @pytest.mark.asyncio
    async def test_calculate_unknown_indicator(self) -> None:
        engine = IndicatorEngine()
        ctx = make_ctx()
        with pytest.raises(ValueError, match="Unknown indicator"):
            await engine.calculate("nonexistent", ctx)

    @pytest.mark.asyncio
    async def test_calculate_caches_result(self) -> None:
        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        cache = IndicatorCache(default_ttl_ms=60000)
        engine = IndicatorEngine(registry=reg, cache=cache)
        ctx = make_ctx()
        result1 = await engine.calculate("plus_one", ctx)
        result2 = await engine.calculate("plus_one", ctx)
        assert result2 is result1  # cached, same object

    @pytest.mark.asyncio
    async def test_calculate_bypasses_cache_on_ttl_expiry(self) -> None:
        import asyncio

        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        cache = IndicatorCache(default_ttl_ms=50)
        engine = IndicatorEngine(registry=reg, cache=cache)
        ctx = make_ctx()
        result1 = await engine.calculate("plus_one", ctx)
        await asyncio.sleep(0.06)
        result2 = await engine.calculate("plus_one", ctx)
        assert result2 is not result1

    @pytest.mark.asyncio
    async def test_calculate_records_health_success(self) -> None:
        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        health = IndicatorHealth()
        engine = IndicatorEngine(registry=reg, health=health)
        ctx = make_ctx()
        await engine.calculate("plus_one", ctx)
        stats = health.get_stats("plus_one")
        assert stats.call_count == 1
        assert stats.total_time_ms > 0

    @pytest.mark.asyncio
    async def test_calculate_records_health_error(self) -> None:
        reg = IndicatorRegistry()
        reg.register("error_indicator", ErrorIndicator)
        health = IndicatorHealth()
        engine = IndicatorEngine(registry=reg, health=health)
        ctx = make_ctx()
        with pytest.raises(ValueError):
            await engine.calculate("error_indicator", ctx)
        stats = health.get_stats("error_indicator")
        assert stats.error_count == 1
        assert stats.last_error == "intentional test error"

    @pytest.mark.asyncio
    async def test_calculate_many(self) -> None:
        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        reg.register("double", DoubleIndicator)
        engine = IndicatorEngine(registry=reg)
        ctx = make_ctx()
        results = await engine.calculate_many(["plus_one", "double"], ctx)
        assert set(results.keys()) == {"plus_one", "double"}
        assert results["plus_one"].indicator == "plus_one"
        assert results["double"].indicator == "double"

    @pytest.mark.asyncio
    async def test_calculate_many_empty(self) -> None:
        engine = IndicatorEngine()
        ctx = make_ctx()
        results = await engine.calculate_many([], ctx)
        assert results == {}

    @pytest.mark.asyncio
    async def test_calculate_many_with_cache(self) -> None:
        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        cache = IndicatorCache(default_ttl_ms=60000)
        engine = IndicatorEngine(registry=reg, cache=cache)
        ctx = make_ctx()
        results1 = await engine.calculate_many(["plus_one"], ctx)
        results2 = await engine.calculate_many(["plus_one"], ctx)
        # Second call returns cached result
        assert results2["plus_one"] is results1["plus_one"]

    def test_pipeline(self) -> None:
        reg = IndicatorRegistry()
        reg.register("plus_one", PlusOneIndicator)
        reg.register("double", DoubleIndicator)
        engine = IndicatorEngine(registry=reg)
        p = engine.pipeline(["plus_one", "double"])
        assert isinstance(p, IndicatorPipeline)
        assert len(p.indicators) == 2
        assert isinstance(p.indicators[0], PlusOneIndicator)
        assert isinstance(p.indicators[1], DoubleIndicator)

    def test_pipeline_empty(self) -> None:
        engine = IndicatorEngine()
        p = engine.pipeline([])
        assert len(p.indicators) == 0

    def test_register_indicator(self) -> None:
        reg = IndicatorRegistry()
        engine = IndicatorEngine(registry=reg)
        engine.register_indicator(PlusOneIndicator)
        assert "plus_one" in reg
        assert reg.get("plus_one") is PlusOneIndicator

    def test_list_indicators(self) -> None:
        reg = IndicatorRegistry()
        reg.register("double", DoubleIndicator)
        reg.register("plus_one", PlusOneIndicator)
        engine = IndicatorEngine(registry=reg)
        assert engine.list_indicators() == ["double", "plus_one"]

    def test_list_indicators_empty(self) -> None:
        reg = IndicatorRegistry()
        engine = IndicatorEngine(registry=reg)
        assert engine.list_indicators() == []


# ── IndicatorPipeline ────────────────────────────────────────────


class TestIndicatorPipeline:
    @pytest.mark.asyncio
    async def test_run(self) -> None:
        indicators = [PlusOneIndicator(), DoubleIndicator()]
        pipeline = IndicatorPipeline(indicators)
        ctx = make_ctx()
        results = await pipeline.run(ctx)
        assert set(results.keys()) == {"plus_one", "double"}
        assert results["plus_one"].indicator == "plus_one"
        assert results["double"].indicator == "double"

    @pytest.mark.asyncio
    async def test_run_empty_pipeline(self) -> None:
        pipeline = IndicatorPipeline([])
        ctx = make_ctx()
        results = await pipeline.run(ctx)
        assert results == {}

    @pytest.mark.asyncio
    async def test_run_with_cache(self) -> None:
        cache = IndicatorCache(default_ttl_ms=60000)
        indicators = [PlusOneIndicator(), DoubleIndicator()]
        pipeline = IndicatorPipeline(indicators)
        ctx = make_ctx()
        results1 = await pipeline.run(ctx, cache=cache)
        results2 = await pipeline.run(ctx, cache=cache)
        assert results2["plus_one"] is results1["plus_one"]
        assert results2["double"] is results1["double"]

    @pytest.mark.asyncio
    async def test_run_independent_indicators(self) -> None:
        """Each indicator gets same context, previous results not shared via context."""
        indicators = [PlusOneIndicator(), DoubleIndicator()]
        pipeline = IndicatorPipeline(indicators)
        ctx = make_ctx()
        results = await pipeline.run(ctx)
        # both operate on same original context closes
        assert results["plus_one"].values[0] == Decimal("103")  # 102 + 1
        assert results["double"].values[0] == Decimal("204")  # 102 * 2

    def test_indicators_property_returns_copy(self) -> None:
        indicators = [PlusOneIndicator()]
        pipeline = IndicatorPipeline(indicators)
        returned = pipeline.indicators
        returned.append(DoubleIndicator())
        assert len(pipeline.indicators) == 1  # original unchanged
