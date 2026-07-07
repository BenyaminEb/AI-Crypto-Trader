"""Execution reporting — format orders, fills, positions for export.

Produces dict-based reports suitable for logging, API responses,
or persistence.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.execution.base import (
    ExecutionFill,
    ExecutionOrder,
    PositionRecord,
)


class ExecutionReport:
    """Static methods for building human-readable reports."""

    @staticmethod
    def order_report(orders: list[ExecutionOrder]) -> dict[str, Any]:
        """Aggregate report over a list of orders."""
        total_quantity = sum(
            (o.quantity for o in orders), Decimal("0")
        )
        total_filled = sum(
            (o.filled_quantity for o in orders), Decimal("0")
        )
        avg_fill = None
        filled_orders = [o for o in orders if o.average_fill_price is not None]
        if filled_orders:
            total_val = sum(
                (o.average_fill_price * o.filled_quantity for o in filled_orders),
                Decimal("0"),
            )
            if total_filled > Decimal("0"):
                avg_fill = total_val / total_filled

        return {
            "total_orders": len(orders),
            "total_quantity": str(total_quantity),
            "total_filled": str(total_filled),
            "average_fill_price": str(avg_fill) if avg_fill else None,
            "by_state": ExecutionReport._group_by_state(orders),
            "by_side": ExecutionReport._group_by_side(orders),
        }

    @staticmethod
    def fill_report(fills: list[ExecutionFill]) -> dict[str, Any]:
        """Aggregate report over a list of fills."""
        total_value = sum(
            (f.price * f.quantity for f in fills), Decimal("0")
        )
        total_commission = sum(
            (f.commission for f in fills), Decimal("0")
        )
        total_pnl = sum(
            (f.realized_pnl for f in fills), Decimal("0")
        )

        return {
            "total_fills": len(fills),
            "total_volume": str(total_value),
            "total_commission": str(total_commission),
            "total_realized_pnl": str(total_pnl),
        }

    @staticmethod
    def position_report(positions: list[PositionRecord]) -> dict[str, Any]:
        """Aggregate report over a list of positions."""
        open_positions = [p for p in positions if p.close_time is None]
        closed_positions = [p for p in positions if p.close_time is not None]

        return {
            "total_positions": len(positions),
            "open_positions": len(open_positions),
            "closed_positions": len(closed_positions),
            "total_realized_pnl": str(
                sum((p.realized_pnl for p in positions), Decimal("0"))
            ),
            "total_unrealized_pnl": str(
                sum((p.unrealized_pnl for p in open_positions), Decimal("0"))
            ),
        }

    @staticmethod
    def _group_by_state(
        orders: list[ExecutionOrder],
    ) -> dict[str, int]:
        """Group orders by their current state."""
        groups: dict[str, int] = {}
        for o in orders:
            key = o.state.value
            groups[key] = groups.get(key, 0) + 1
        return groups

    @staticmethod
    def _group_by_side(
        orders: list[ExecutionOrder],
    ) -> dict[str, int]:
        """Group orders by side."""
        groups: dict[str, int] = {}
        for o in orders:
            key = o.side.value if hasattr(o.side, "value") else str(o.side)
            groups[key] = groups.get(key, 0) + 1
        return groups
