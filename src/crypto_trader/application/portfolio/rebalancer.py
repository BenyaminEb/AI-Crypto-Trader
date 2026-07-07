"""Rebalancer — determines if portfolio needs rebalancing."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

DECIMAL_ZERO = Decimal("0")


class Rebalancer:
    """Determines rebalance needs based on allocation drift."""

    def __init__(self, threshold_percent: Decimal = Decimal("5")) -> None:
        self._threshold = threshold_percent

    @property
    def threshold_percent(self) -> Decimal:
        return self._threshold

    def needs_rebalance(
        self,
        current_allocation: dict[str, Decimal],
        target_allocation: dict[str, Decimal],
    ) -> bool:
        """True if any allocation drifted beyond threshold."""
        for symbol, target_pct in target_allocation.items():
            current_pct = current_allocation.get(symbol, DECIMAL_ZERO)
            if abs(current_pct - target_pct) > self._threshold:
                return True
        return False

    def rebalance_actions(
        self,
        current_allocation: dict[str, Decimal],
        target_allocation: dict[str, Decimal],
    ) -> list[dict[str, Any]]:
        """Generate rebalance actions to fix drift."""
        actions: list[dict[str, Any]] = []
        for symbol, target_pct in target_allocation.items():
            current_pct = current_allocation.get(symbol, DECIMAL_ZERO)
            drift = current_pct - target_pct
            if abs(drift) > self._threshold:
                actions.append({
                    "symbol": symbol,
                    "current_pct": str(current_pct),
                    "target_pct": str(target_pct),
                    "drift": str(drift),
                    "action": "reduce" if drift > DECIMAL_ZERO else "increase",
                })
        return actions
