"""Tests for IndicatorRegistry, IndicatorFactory, get_indicator_registry."""
from __future__ import annotations

from dataclasses import dataclass

import pytest

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.registry import (
    IndicatorFactory,
    IndicatorRegistry,
    get_indicator_registry,
)


# ── stubs ────────────────────────────────────────────────────────


@dataclass
class DummyIndicator(BaseIndicator):
    """Stub indicator for registry tests."""

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="dummy",
            version="1.0.0",
            description="Dummy indicator",
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        return IndicatorResult(
            indicator="dummy",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
        )


@dataclass
class AnotherIndicator(BaseIndicator):
    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(name="another")

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        return IndicatorResult(
            indicator="another",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
        )


class NonIndicator:
    pass


# ── IndicatorRegistry ────────────────────────────────────────────


class TestIndicatorRegistry:
    def test_empty_registry(self) -> None:
        reg = IndicatorRegistry()
        assert len(reg) == 0
        assert reg.list() == []

    def test_register_and_get(self) -> None:
        reg = IndicatorRegistry()
        reg.register("dummy", DummyIndicator)
        assert "dummy" in reg
        assert reg.get("dummy") is DummyIndicator

    def test_register_normalizes_name(self) -> None:
        reg = IndicatorRegistry()
        reg.register("Dummy-Indicator", DummyIndicator)
        assert "dummy-indicator" in reg
        assert reg.get("DUMMY-INDICATOR") is DummyIndicator

    def test_register_overwrite_warning(self) -> None:
        """Should overwrite silently (warning logged)."""
        reg = IndicatorRegistry()
        reg.register("dummy", DummyIndicator)
        reg.register("dummy", AnotherIndicator)
        assert reg.get("dummy") is AnotherIndicator

    def test_unregister(self) -> None:
        reg = IndicatorRegistry()
        reg.register("dummy", DummyIndicator)
        reg.unregister("dummy")
        assert "dummy" not in reg
        assert reg.get("dummy") is None

    def test_unregister_normalizes_name(self) -> None:
        reg = IndicatorRegistry()
        reg.register("dummy", DummyIndicator)
        reg.unregister("DUMMY")
        assert reg.get("dummy") is None

    def test_unregister_nonexistent(self) -> None:
        reg = IndicatorRegistry()
        reg.unregister("nonexistent")  # should not raise

    def test_list_sorted(self) -> None:
        reg = IndicatorRegistry()
        reg.register("zulu", DummyIndicator)
        reg.register("alpha", DummyIndicator)
        reg.register("beta", DummyIndicator)
        assert reg.list() == ["alpha", "beta", "zulu"]

    def test_get_nonexistent(self) -> None:
        reg = IndicatorRegistry()
        assert reg.get("nonexistent") is None

    def test_contains_nonexistent(self) -> None:
        reg = IndicatorRegistry()
        assert "nonexistent" not in reg

    def test_len(self) -> None:
        reg = IndicatorRegistry()
        assert len(reg) == 0
        reg.register("a", DummyIndicator)
        reg.register("b", DummyIndicator)
        assert len(reg) == 2


# ── IndicatorFactory ─────────────────────────────────────────────


class TestIndicatorFactory:
    def test_create(self) -> None:
        reg = IndicatorRegistry()
        reg.register("dummy", DummyIndicator)
        factory = IndicatorFactory(reg)
        indicator = factory.create("dummy")
        assert isinstance(indicator, DummyIndicator)
        assert indicator.meta.name == "dummy"

    def test_create_with_params(self) -> None:
        """Factory passes params to indicator constructor."""

        @dataclass
        class ParamIndicator(BaseIndicator):
            period: int = 14

            @property
            def meta(self) -> IndicatorMeta:
                return IndicatorMeta(name="param_indicator")

            async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
                return IndicatorResult(
                    indicator="param_indicator",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                )

        reg = IndicatorRegistry()
        reg.register("param_indicator", ParamIndicator)
        factory = IndicatorFactory(reg)
        indicator = factory.create("param_indicator", period=20)
        assert indicator.period == 20

    def test_create_uses_provided_registry(self) -> None:
        reg = IndicatorRegistry()
        factory = IndicatorFactory(reg)
        assert factory.list_available() == []

    def test_create_unknown_indicator(self) -> None:
        reg = IndicatorRegistry()
        factory = IndicatorFactory(reg)
        with pytest.raises(ValueError) as exc:
            factory.create("nonexistent")
        assert "Unknown indicator" in str(exc.value)
        assert "nonexistent" in str(exc.value)

    def test_create_via_registry_name(self) -> None:
        reg = IndicatorRegistry()
        reg.register("dummy", DummyIndicator)
        factory = IndicatorFactory(reg)
        indicator = factory.create("DUMMY")
        assert isinstance(indicator, DummyIndicator)

    def test_list_available(self) -> None:
        reg = IndicatorRegistry()
        reg.register("alpha", DummyIndicator)
        reg.register("beta", AnotherIndicator)
        factory = IndicatorFactory(reg)
        assert factory.list_available() == ["alpha", "beta"]


# ── get_indicator_registry singleton ─────────────────────────────


class TestGetIndicatorRegistry:
    def test_singleton_returns_registry(self) -> None:
        reg = get_indicator_registry()
        assert isinstance(reg, IndicatorRegistry)

    def test_singleton_returns_same_instance(self) -> None:
        reg1 = get_indicator_registry()
        reg2 = get_indicator_registry()
        assert reg1 is reg2

    def test_singleton_can_register(self) -> None:
        reg = get_indicator_registry()
        reg.register("test_get", DummyIndicator)
        assert "test_get" in reg
        reg.unregister("test_get")  # cleanup
