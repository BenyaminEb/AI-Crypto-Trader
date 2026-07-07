"""Tests for Rebalancer."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.portfolio.rebalancer import Rebalancer


@pytest.fixture
def rebalancer() -> Rebalancer:
    return Rebalancer()


class TestRebalancer:
    def test_default_threshold(self, rebalancer: Rebalancer) -> None:
        assert rebalancer.threshold_percent == Decimal("5")

    def test_custom_threshold(self) -> None:
        r = Rebalancer(threshold_percent=Decimal("10"))
        assert r.threshold_percent == Decimal("10")

    def test_needs_rebalance_false(self, rebalancer: Rebalancer) -> None:
        """All allocations within threshold."""
        current = {"BTC/USDT": Decimal("50"), "ETH/USDT": Decimal("30")}
        target = {"BTC/USDT": Decimal("48"), "ETH/USDT": Decimal("32")}
        assert rebalancer.needs_rebalance(current, target) is False

    def test_needs_rebalance_true(self, rebalancer: Rebalancer) -> None:
        """One allocation drifted beyond threshold."""
        current = {"BTC/USDT": Decimal("60"), "ETH/USDT": Decimal("20")}
        target = {"BTC/USDT": Decimal("50"), "ETH/USDT": Decimal("30")}
        assert rebalancer.needs_rebalance(current, target) is True

    def test_needs_rebalance_at_threshold(self, rebalancer: Rebalancer) -> None:
        """Drift exactly at threshold should NOT trigger rebalance."""
        current = {"BTC/USDT": Decimal("55")}
        target = {"BTC/USDT": Decimal("50")}
        # drift = 5, threshold = 5. 5 > 5 is false
        assert rebalancer.needs_rebalance(current, target) is False

    def test_needs_rebalance_empty_current(self, rebalancer: Rebalancer) -> None:
        """Empty current allocation means 0% which drifts from target."""
        current = {}
        target = {"BTC/USDT": Decimal("50")}
        # |0 - 50| = 50 > 5 → True
        assert rebalancer.needs_rebalance(current, target) is True

    def test_needs_rebalance_empty_target(self, rebalancer: Rebalancer) -> None:
        current = {"BTC/USDT": Decimal("50")}
        target = {}
        # No target entries to check → no drift detected
        assert rebalancer.needs_rebalance(current, target) is False

    def test_rebalance_actions_some_drift(self, rebalancer: Rebalancer) -> None:
        current = {"BTC/USDT": Decimal("60"), "ETH/USDT": Decimal("30")}
        target = {"BTC/USDT": Decimal("50"), "ETH/USDT": Decimal("30")}
        actions = rebalancer.rebalance_actions(current, target)
        assert len(actions) == 1
        assert actions[0]["symbol"] == "BTC/USDT"
        assert actions[0]["action"] == "reduce"
        assert actions[0]["drift"] == "10"

    def test_rebalance_actions_increase(self, rebalancer: Rebalancer) -> None:
        current = {"BTC/USDT": Decimal("40")}
        target = {"BTC/USDT": Decimal("50")}
        actions = rebalancer.rebalance_actions(current, target)
        assert len(actions) == 1
        assert actions[0]["action"] == "increase"

    def test_rebalance_actions_no_drift(self, rebalancer: Rebalancer) -> None:
        current = {"BTC/USDT": Decimal("50")}
        target = {"BTC/USDT": Decimal("48")}
        actions = rebalancer.rebalance_actions(current, target)
        assert actions == []

    def test_rebalance_actions_mixed(self, rebalancer: Rebalancer) -> None:
        current = {"BTC/USDT": Decimal("60"), "ETH/USDT": Decimal("25"), "SOL/USDT": Decimal("15")}
        target = {"BTC/USDT": Decimal("50"), "ETH/USDT": Decimal("30"), "SOL/USDT": Decimal("20")}
        actions = rebalancer.rebalance_actions(current, target)
        # BTC: drift=10>5, ETH: drift=-5 not >5, SOL: drift=-5 not >5
        assert len(actions) == 1
        assert actions[0]["symbol"] == "BTC/USDT"

    def test_rebalance_actions_within_threshold(self) -> None:
        """All within custom threshold."""
        r = Rebalancer(threshold_percent=Decimal("10"))
        current = {"BTC/USDT": Decimal("55"), "ETH/USDT": Decimal("45")}
        target = {"BTC/USDT": Decimal("50"), "ETH/USDT": Decimal("50")}
        assert r.rebalance_actions(current, target) == []
