"""AllocationEngine — calculates asset allocation from positions."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

DECIMAL_ZERO = Decimal("0")


class AllocationEngine:
    """Calculates portfolio allocation percentages.

    Pure calculation — no side effects.
    """

    @staticmethod
    def allocation_by_symbol(
        positions: list[dict[str, Any]],
        total_equity: Decimal,
    ) -> dict[str, Decimal]:
        """Calculate allocation percentage per symbol."""
        result: dict[str, Decimal] = {}
        for pos in positions:
            sym = pos.get("symbol", "unknown")
            val = Decimal(pos.get("current_price", "0")) * Decimal(pos.get("quantity", "0"))
            if total_equity > DECIMAL_ZERO:
                result[sym] = (val / total_equity * Decimal("100")).quantize(Decimal("0.01"))
            else:
                result[sym] = DECIMAL_ZERO
        return result

    @staticmethod
    def allocation_by_side(
        positions: list[dict[str, Any]],
        total_equity: Decimal,
    ) -> dict[str, Decimal]:
        """Allocation split by long vs short."""
        long_val = DECIMAL_ZERO
        short_val = DECIMAL_ZERO
        for pos in positions:
            val = Decimal(pos.get("current_price", "0")) * Decimal(pos.get("quantity", "0"))
            if pos.get("side") == "SHORT":
                short_val += val
            else:
                long_val += val
        result: dict[str, Decimal] = {}
        if total_equity > DECIMAL_ZERO:
            result["long"] = (long_val / total_equity * Decimal("100")).quantize(Decimal("0.01"))
            result["short"] = (short_val / total_equity * Decimal("100")).quantize(Decimal("0.01"))
            result["cash"] = (max(DECIMAL_ZERO, total_equity - long_val - short_val) / total_equity * Decimal("100")).quantize(Decimal("0.01"))
        return result
