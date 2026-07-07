"""Tests for StrategyRegistry and StrategyFactory."""
from __future__ import annotations

from typing import Any

import pytest

from crypto_trader.application.strategy.base import BaseStrategy, Signal, StrategyMeta, TradingDecision
from crypto_trader.application.strategy.registry import (
    StrategyFactory,
    StrategyRegistry,
    get_strategy_registry,
)


class DummyStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(name="dummy")

    async def evaluate(self, ctx: Any) -> Signal:
        return Signal(
            strategy="dummy", strategy_version="1.0",
            exchange="test", symbol="BTC/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )


class AnotherStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(name="another")

    async def evaluate(self, ctx: Any) -> Signal:
        return Signal(
            strategy="another", strategy_version="1.0",
            exchange="test", symbol="ETH/USDT", timeframe="1m",
            decision=TradingDecision.HOLD,
        )


@pytest.fixture
def registry() -> StrategyRegistry:
    return StrategyRegistry()


@pytest.fixture
def factory(registry: StrategyRegistry) -> StrategyFactory:
    return StrategyFactory(registry)


class TestStrategyRegistry:
    def test_empty_registry(self, registry: StrategyRegistry) -> None:
        assert len(registry) == 0
        assert registry.list() == []

    def test_register_and_get(self, registry: StrategyRegistry) -> None:
        registry.register("dummy", DummyStrategy)
        cls = registry.get("dummy")
        assert cls is DummyStrategy

    def test_register_normalises_name(self, registry: StrategyRegistry) -> None:
        registry.register("  DUMMY  ", DummyStrategy)
        assert registry.get("dummy") is DummyStrategy
        assert registry.get("  DUMMY  ") is DummyStrategy

    def test_register_overwrite_warning(self, registry: StrategyRegistry, caplog: pytest.LogCaptureFixture) -> None:
        registry.register("dummy", DummyStrategy)
        registry.register("dummy", AnotherStrategy)
        assert "Overwriting" in caplog.text

    def test_unregister(self, registry: StrategyRegistry) -> None:
        registry.register("dummy", DummyStrategy)
        assert registry.get("dummy") is DummyStrategy
        registry.unregister("dummy")
        assert registry.get("dummy") is None

    def test_unregister_nonexistent(self, registry: StrategyRegistry) -> None:
        registry.unregister("nonexistent")  # Should not raise

    def test_contains(self, registry: StrategyRegistry) -> None:
        registry.register("dummy", DummyStrategy)
        assert "dummy" in registry
        assert "Dummy" in registry  # case insensitive
        assert "nonexistent" not in registry

    def test_list_sorted(self, registry: StrategyRegistry) -> None:
        registry.register("z_strat", AnotherStrategy)
        registry.register("a_strat", DummyStrategy)
        assert registry.list() == ["a_strat", "z_strat"]

    def test_get_nonexistent(self, registry: StrategyRegistry) -> None:
        assert registry.get("nonexistent") is None

    def test_len(self, registry: StrategyRegistry) -> None:
        registry.register("dummy", DummyStrategy)
        registry.register("another", AnotherStrategy)
        assert len(registry) == 2


class TestStrategyFactory:
    def test_create(self, registry: StrategyRegistry) -> None:
        registry.register("dummy", DummyStrategy)
        factory = StrategyFactory(registry)
        instance = factory.create("dummy")
        assert isinstance(instance, DummyStrategy)

    def test_create_with_params(self, registry: StrategyRegistry) -> None:
        """Test that factory passes kwargs to strategy constructor."""

        class ParamStrategy(BaseStrategy):
            def __init__(self, custom_param: str = "default") -> None:
                self.custom_param = custom_param

            @property
            def meta(self) -> StrategyMeta:
                return StrategyMeta(name="param_strat")

            async def evaluate(self, ctx: Any) -> Signal:
                return Signal(
                    strategy="param_strat", strategy_version="1.0",
                    exchange="test", symbol="BTC/USDT", timeframe="1m",
                    decision=TradingDecision.HOLD,
                )

        registry.register("param_strat", ParamStrategy)
        f = StrategyFactory(registry)
        instance = f.create("param_strat", custom_param="hello")
        assert instance.custom_param == "hello"

    def test_create_unknown(self, factory: StrategyFactory) -> None:
        with pytest.raises(ValueError, match="Unknown strategy"):
            factory.create("nonexistent")

    def test_list_available(self, registry: StrategyRegistry) -> None:
        registry.register("dummy", DummyStrategy)
        factory = StrategyFactory(registry)
        assert factory.list_available() == ["dummy"]

    def test_create_with_default_registry(self) -> None:
        """Test factory uses global registry by default."""
        reg = get_strategy_registry()
        reg.register("global_test", DummyStrategy)
        f = StrategyFactory()
        instance = f.create("global_test")
        assert isinstance(instance, DummyStrategy)
        # Cleanup
        reg.unregister("global_test")


class TestGetStrategyRegistry:
    def test_singleton(self) -> None:
        r1 = get_strategy_registry()
        r2 = get_strategy_registry()
        assert r1 is r2
