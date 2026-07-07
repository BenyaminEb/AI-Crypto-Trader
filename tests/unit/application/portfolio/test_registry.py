"""Tests for PortfolioMetricRegistry and PortfolioMetricFactory."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.portfolio.base import (
    BasePortfolioMetric,
    PortfolioSnapshot,
)
from crypto_trader.application.portfolio.registry import (
    PortfolioMetricFactory,
    PortfolioMetricRegistry,
    get_portfolio_metric_registry,
)


class DummyMetric(BasePortfolioMetric):
    @property
    def name(self) -> str:
        return "dummy"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        return "42"


class AnotherMetric(BasePortfolioMetric):
    @property
    def name(self) -> str:
        return "another"

    async def compute(self, snapshot: PortfolioSnapshot, history: tuple[PortfolioSnapshot, ...]) -> str:
        return "0"


@pytest.fixture
def registry() -> PortfolioMetricRegistry:
    return PortfolioMetricRegistry()


@pytest.fixture
def factory(registry: PortfolioMetricRegistry) -> PortfolioMetricFactory:
    return PortfolioMetricFactory(registry)


class TestPortfolioMetricRegistry:
    def test_empty(self, registry: PortfolioMetricRegistry) -> None:
        assert len(registry) == 0
        assert registry.list() == []

    def test_register_and_get(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("dummy", DummyMetric)
        cls = registry.get("dummy")
        assert cls is DummyMetric

    def test_register_normalises(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("  DUMMY  ", DummyMetric)
        assert registry.get("dummy") is DummyMetric

    def test_register_overwrite_warning(self, registry: PortfolioMetricRegistry, caplog: pytest.LogCaptureFixture) -> None:
        registry.register("dummy", DummyMetric)
        registry.register("dummy", AnotherMetric)
        assert "Overwriting" in caplog.text

    def test_get_nonexistent(self, registry: PortfolioMetricRegistry) -> None:
        assert registry.get("nonexistent") is None

    def test_contains(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("dummy", DummyMetric)
        assert "dummy" in registry
        assert "nonexistent" not in registry

    def test_list_sorted(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("z_metric", AnotherMetric)
        registry.register("a_metric", DummyMetric)
        assert registry.list() == ["a_metric", "z_metric"]

    def test_len(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("dummy", DummyMetric)
        registry.register("another", AnotherMetric)
        assert len(registry) == 2


class TestPortfolioMetricFactory:
    def test_create(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("dummy", DummyMetric)
        factory = PortfolioMetricFactory(registry)
        instance = factory.create("dummy")
        assert isinstance(instance, DummyMetric)

    def test_create_unknown(self, factory: PortfolioMetricFactory) -> None:
        with pytest.raises(ValueError, match="Unknown metric"):
            factory.create("nonexistent")

    def test_list_available(self, registry: PortfolioMetricRegistry) -> None:
        registry.register("dummy", DummyMetric)
        factory = PortfolioMetricFactory(registry)
        assert factory.list_available() == ["dummy"]

    def test_create_with_default_registry(self) -> None:
        reg = get_portfolio_metric_registry()
        import uuid
        test_name = f"global_test_portfolio_{uuid.uuid4().hex[:8]}"
        reg.register(test_name, DummyMetric)
        f = PortfolioMetricFactory()
        instance = f.create(test_name)
        assert isinstance(instance, DummyMetric)
        # No unregister method, just let it be


class TestGetPortfolioMetricRegistry:
    def test_singleton(self) -> None:
        r1 = get_portfolio_metric_registry()
        r2 = get_portfolio_metric_registry()
        assert r1 is r2
