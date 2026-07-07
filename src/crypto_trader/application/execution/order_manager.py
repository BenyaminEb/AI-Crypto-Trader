"""Production-grade Order Management System.

Tracks every order, fill, child/parent relationships.
Thread-safe for async access via plain dicts (single-event-loop
assumption — use a lock wrapper if sharing across loops).
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from crypto_trader.application.execution.base import (
    ExecutionFill,
    ExecutionOrder,
)


class OrderManager:
    """In-memory order and fill store.

    Maintains indexes by client_order_id, symbol, and strategy_id
    for fast lookups.
    """

    def __init__(self) -> None:
        self._orders: dict[str, ExecutionOrder] = {}
        self._orders_by_client_id: dict[str, str] = {}  # client_order_id → order_id
        self._fills: dict[str, ExecutionFill] = {}
        self._orders_by_symbol: dict[str, list[str]] = {}
        self._orders_by_strategy: dict[str, list[str]] = {}

    # ── Order lifecycle ──────────────────────────────────────────

    def add_order(self, order: ExecutionOrder) -> None:
        """Register a new order."""
        self._orders[order.order_id] = order
        if order.client_order_id:
            self._orders_by_client_id[order.client_order_id] = order.order_id
        self._orders_by_symbol.setdefault(order.symbol, []).append(order.order_id)
        if order.strategy_id:
            self._orders_by_strategy.setdefault(order.strategy_id, []).append(
                order.order_id
            )

    def get_order(self, order_id: str) -> ExecutionOrder | None:
        """Lookup by execution-layer order ID."""
        return self._orders.get(order_id)

    def get_order_by_client_id(self, client_id: str) -> ExecutionOrder | None:
        """Lookup by client-assigned order ID."""
        order_id = self._orders_by_client_id.get(client_id)
        if order_id is None:
            return None
        return self._orders.get(order_id)

    def update_order(self, order_id: str, **updates: Any) -> ExecutionOrder | None:
        """Replace an order with a new instance carrying updated fields.

        Returns the new ExecutionOrder, or None if order_id unknown.
        """
        existing = self._orders.get(order_id)
        if existing is None:
            return None

        new_order = ExecutionOrder(
            order_id=updates.get("order_id", existing.order_id),
            exchange_order_id=updates.get("exchange_order_id", existing.exchange_order_id),
            exchange=updates.get("exchange", existing.exchange),
            symbol=updates.get("symbol", existing.symbol),
            side=updates.get("side", existing.side),
            order_type=updates.get("order_type", existing.order_type),
            quantity=updates.get("quantity", existing.quantity),
            price=updates.get("price", existing.price),
            stop_price=updates.get("stop_price", existing.stop_price),
            time_in_force=updates.get("time_in_force", existing.time_in_force),
            state=updates.get("state", existing.state),
            filled_quantity=updates.get("filled_quantity", existing.filled_quantity),
            remaining_quantity=updates.get("remaining_quantity", existing.remaining_quantity),
            average_fill_price=updates.get("average_fill_price", existing.average_fill_price),
            cumulative_commission=updates.get(
                "cumulative_commission", existing.cumulative_commission
            ),
            realized_pnl=updates.get("realized_pnl", existing.realized_pnl),
            unrealized_pnl=updates.get("unrealized_pnl", existing.unrealized_pnl),
            fills=updates.get("fills", existing.fills),
            client_order_id=updates.get("client_order_id", existing.client_order_id),
            strategy_id=updates.get("strategy_id", existing.strategy_id),
            parent_order_id=updates.get("parent_order_id", existing.parent_order_id),
            child_order_ids=updates.get("child_order_ids", existing.child_order_ids),
            created_at=updates.get("created_at", existing.created_at),
            updated_at=updates.get("updated_at", existing.updated_at),
            execution_latency_ms=updates.get(
                "execution_latency_ms", existing.execution_latency_ms
            ),
        )

        self._orders[order_id] = new_order
        return new_order

    # ── Fills ─────────────────────────────────────────────────────

    def add_fill(self, fill: ExecutionFill) -> None:
        """Store a fill event."""
        self._fills[fill.fill_id] = fill

    def get_fills(self, order_id: str) -> tuple[ExecutionFill, ...]:
        """All fills for a given order."""
        return tuple(f for f in self._fills.values() if f.order_id == order_id)

    # ── Queries ───────────────────────────────────────────────────

    def get_orders_by_symbol(self, symbol: str) -> tuple[ExecutionOrder, ...]:
        """All orders for a symbol (fast index lookup)."""
        order_ids = self._orders_by_symbol.get(symbol, [])
        return tuple(self._orders[oid] for oid in order_ids if oid in self._orders)

    def get_orders_by_strategy(self, strategy_id: str) -> tuple[ExecutionOrder, ...]:
        """All orders associated with a strategy."""
        order_ids = self._orders_by_strategy.get(strategy_id, [])
        return tuple(self._orders[oid] for oid in order_ids if oid in self._orders)

    def get_open_orders(self) -> tuple[ExecutionOrder, ...]:
        """All orders in a non-terminal state."""
        from crypto_trader.application.execution.execution_state import (
            ExecutionStateMachine,
        )

        return tuple(
            o
            for o in self._orders.values()
            if not ExecutionStateMachine.is_terminal(o.state)
        )

    def get_all_orders(self) -> tuple[ExecutionOrder, ...]:
        """Every order tracked."""
        return tuple(self._orders.values())

    # ── Counts ────────────────────────────────────────────────────

    def get_order_count(self) -> int:
        return len(self._orders)

    def get_fill_count(self) -> int:
        return len(self._fills)
