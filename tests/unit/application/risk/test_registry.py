"""Tests for RiskRegistry and RiskFactory."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.risk.base import BaseRiskModel, RiskDecision, RiskLimits, RiskProfile
from crypto_trader.application.risk.registry import (
    RiskFactory,
    RiskRegistry,
    get_risk_registry,
)


class DummyRisk(BaseRiskModel):
    @property
    def name(self) -> str:
        return "dummy"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        return RiskDecision.APPROVED, None, {}


class AnotherRisk(BaseRiskModel):
    @property
    def name(self) -> str:
        return "another"

    async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        return RiskDecision.APPROVED, None, {}


@pytest.fixture
def registry() -> RiskRegistry:
    return RiskRegistry()


@pytest.fixture
def factory(registry: RiskRegistry) -> RiskFactory:
    return RiskFactory(registry)


class TestRiskRegistry:
    def test_empty(self, registry: RiskRegistry) -> None:
        assert len(registry) == 0
        assert registry.list() == []

    def test_register_and_get(self, registry: RiskRegistry) -> None:
        registry.register("dummy", DummyRisk)
        cls = registry.get("dummy")
        assert cls is DummyRisk

    def test_register_normalises(self, registry: RiskRegistry) -> None:
        registry.register("  DUMMY  ", DummyRisk)
        assert registry.get("dummy") is DummyRisk
        assert registry.get("  DUMMY  ") is DummyRisk

    def test_register_overwrite_warning(self, registry: RiskRegistry, caplog: pytest.LogCaptureFixture) -> None:
        registry.register("dummy", DummyRisk)
        registry.register("dummy", AnotherRisk)
        assert "Overwriting" in caplog.text

    def test_get_nonexistent(self, registry: RiskRegistry) -> None:
        assert registry.get("nonexistent") is None

    def test_contains(self, registry: RiskRegistry) -> None:
        registry.register("dummy", DummyRisk)
        assert "dummy" in registry
        assert "Dummy" in registry
        assert "nonexistent" not in registry

    def test_list_sorted(self, registry: RiskRegistry) -> None:
        registry.register("z_risk", AnotherRisk)
        registry.register("a_risk", DummyRisk)
        assert registry.list() == ["a_risk", "z_risk"]

    def test_len(self, registry: RiskRegistry) -> None:
        registry.register("dummy", DummyRisk)
        registry.register("another", AnotherRisk)
        assert len(registry) == 2


class TestRiskFactory:
    def test_create(self, registry: RiskRegistry) -> None:
        registry.register("dummy", DummyRisk)
        factory = RiskFactory(registry)
        instance = factory.create("dummy")
        assert isinstance(instance, DummyRisk)

    def test_create_with_params(self, registry: RiskRegistry) -> None:
        class ParamRisk(BaseRiskModel):
            def __init__(self, threshold: Decimal = Decimal("0.5")) -> None:
                self.threshold = threshold

            @property
            def name(self) -> str:
                return "param_risk"

            async def evaluate(self, signal: Any, profile: RiskProfile, limits: RiskLimits) -> tuple[RiskDecision, str | None, dict[str, Any]]:
                return RiskDecision.APPROVED, None, {}

        registry.register("param_risk", ParamRisk)
        f = RiskFactory(registry)
        instance = f.create("param_risk", threshold=Decimal("0.8"))
        assert instance.threshold == Decimal("0.8")

    def test_create_unknown(self, factory: RiskFactory) -> None:
        with pytest.raises(ValueError, match="Unknown risk model"):
            factory.create("nonexistent")

    def test_list_available(self, registry: RiskRegistry) -> None:
        registry.register("dummy", DummyRisk)
        factory = RiskFactory(registry)
        assert factory.list_available() == ["dummy"]

    def test_create_with_default_registry(self) -> None:
        reg = get_risk_registry()
        # Use a unique name to avoid collisions with other tests
        import uuid
        test_name = f"global_test_risk_{uuid.uuid4().hex[:8]}"
        reg.register(test_name, DummyRisk)
        f = RiskFactory()
        instance = f.create(test_name)
        assert isinstance(instance, DummyRisk)
        # No unregister method, just let it be


class TestGetRiskRegistry:
    def test_singleton(self) -> None:
        r1 = get_risk_registry()
        r2 = get_risk_registry()
        assert r1 is r2
