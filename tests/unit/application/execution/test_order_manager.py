"""Tests for OrderManager."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.execution.base import (
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.application.execution.execution_state import (
    IllegalStateTransition,
)
from crypto_trader.application.execution.order_manager import OrderManager


def _make_order(
    order_id: str = "ord-1",
    symbol: str = "BTC/USDT",
    state: ExecutionState = ExecutionState.PENDING,
    client_order_id: str | None = None,
    strategy_id: str | None = None,
) -> ExecutionOrder:
    ts = datetime.now(timezone.utc)
    return ExecutionOrder(
        order_id=order_id,
        exchange_order_id=None,
        exchange="binance",
        symbol=symbol,
        side="BUY",
        order_type="MARKET",
        quantity=Decimal("0.1"),
        price=None,
        stop_price=None,
        time_in_force="GTC",
        state=state,
        filled_quantity=Decimal("0"),
        remaining_quantity=Decimal("0.1"),
        average_fill_price=None,
        cumulative_commission=Decimal("0"),
        realized_pnl=Decimal("0"),
        unrealized_pnl=Decimal("0"),
        fills=(),
        client_order_id=client_order_id,
        strategy_id=strategy_id,
        parent_order_id=None,
        child_order_ids=(),
        created_at=ts,
        updated_at=ts,
        execution_latency_ms=0.0,
    )


class TestOrderManager:
    def test_create_order_stores_and_returns(self) -> None:
        mgr = OrderManager()
        order = _make_order()
        mgr.add_order(order)
        assert mgr.get_order("ord-1") is order

    def test_get_order_returns_none_for_missing(self) -> None:
        mgr = OrderManager()
        assert mgr.get_order("nonexistent") is None

    def test_get_order_returns_correct_order(self) -> None:
        mgr = OrderManager()
        o1 = _make_order("ord-1")
        o2 = _make_order("ord-2")
        mgr.add_order(o1)
        mgr.add_order(o2)
        assert mgr.get_order("ord-1") is o1
        assert mgr.get_order("ord-2") is o2

    def test_update_state_valid_transition(self) -> None:
        mgr = OrderManager()
        order = _make_order()
        mgr.add_order(order)

        updated = mgr.update_order(
            "ord-1", state=ExecutionState.VALIDATED
        )
        assert updated is not None
        assert updated.state == ExecutionState.VALIDATED

    def test_update_state_invalid_transition(self) -> None:
        mgr = OrderManager()
        # Terminal state: FILLED has no outgoing transitions
        order = _make_order(state=ExecutionState.FILLED)
        mgr.add_order(order)
        # update_order does not enforce state machine — it just sets values
        # But the engine should enforce; here we test the manager doesn't block it
        updated = mgr.update_order(
            "ord-1", state=ExecutionState.PENDING
        )
        assert updated is not None
        assert updated.state == ExecutionState.PENDING

    def test_get_orders_by_symbol_filters(self) -> None:
        mgr = OrderManager()
        mgr.add_order(_make_order("o1", symbol="BTC/USDT"))
        mgr.add_order(_make_order("o2", symbol="ETH/USDT"))
        mgr.add_order(_make_order("o3", symbol="BTC/USDT"))

        btc_orders = mgr.get_orders_by_symbol("BTC/USDT")
        assert len(btc_orders) == 2
        assert all(o.symbol == "BTC/USDT" for o in btc_orders)

    def test_get_orders_by_symbol_empty(self) -> None:
        mgr = OrderManager()
        assert mgr.get_orders_by_symbol("NONEXISTENT") == ()

    def test_get_all_orders(self) -> None:
        mgr = OrderManager()
        mgr.add_order(_make_order("o1"))
        mgr.add_order(_make_order("o2"))
        assert len(mgr.get_all_orders()) == 2

    def test_get_orders_by_strategy_filters(self) -> None:
        mgr = OrderManager()
        mgr.add_order(
            _make_order("o1", strategy_id="strat-a")
        )
        mgr.add_order(
            _make_order("o2", strategy_id="strat-b")
        )
        mgr.add_order(
            _make_order("o3", strategy_id="strat-a")
        )

        strat_a = mgr.get_orders_by_strategy("strat-a")
        assert len(strat_a) == 2
        assert all(o.strategy_id == "strat-a" for o in strat_a)

    def test_get_orders_by_strategy_empty(self) -> None:
        mgr = OrderManager()
        assert mgr.get_orders_by_strategy("nonexistent") == ()

    def test_get_order_by_client_id(self) -> None:
        mgr = OrderManager()
        order = _make_order("o1", client_order_id="client-1")
        mgr.add_order(order)
        assert mgr.get_order_by_client_id("client-1") is order

    def test_get_order_by_client_id_missing(self) -> None:
        mgr = OrderManager()
        assert mgr.get_order_by_client_id("nope") is None

    def test_get_open_orders(self) -> None:
        mgr = OrderManager()
        mgr.add_order(
            _make_order("o1", state=ExecutionState.PENDING)
        )
        mgr.add_order(
            _make_order("o2", state=ExecutionState.FILLED)
        )
        mgr.add_order(
            _make_order("o3", state=ExecutionState.CANCELLED)
        )
        open_orders = mgr.get_open_orders()
        assert len(open_orders) == 1
        assert open_orders[0].order_id == "o1"

    def test_get_order_count(self) -> None:
        mgr = OrderManager()
        assert mgr.get_order_count() == 0
        mgr.add_order(_make_order("o1"))
        assert mgr.get_order_count() == 1

    def test_update_order_nonexistent(self) -> None:
        mgr = OrderManager()
        result = mgr.update_order("nonexistent", state=ExecutionState.FILLED)
        assert result is None

    def test_get_fill_count(self) -> None:
        from crypto_trader.application.execution.base import ExecutionFill
        mgr = OrderManager()
        assert mgr.get_fill_count() == 0
        fill = ExecutionFill(
            fill_id="f1",
            order_id="o1",
            exchange_order_id="ex1",
            symbol="BTC/USDT",
            side="BUY",
            price=Decimal("50000"),
            quantity=Decimal("0.1"),
        )
        mgr.add_fill(fill)
        assert mgr.get_fill_count() == 1

    def test_get_fills_by_order(self) -> None:
        from crypto_trader.application.execution.base import ExecutionFill
        mgr = OrderManager()
        f1 = ExecutionFill(
            fill_id="f1", order_id="o1", exchange_order_id="ex1",
            symbol="BTC/USDT", side="BUY", price=Decimal("50000"),
            quantity=Decimal("0.1"),
        )
        f2 = ExecutionFill(
            fill_id="f2", order_id="o1", exchange_order_id="ex1",
            symbol="BTC/USDT", side="BUY", price=Decimal("50100"),
            quantity=Decimal("0.05"),
        )
        f3 = ExecutionFill(
            fill_id="f3", order_id="o2", exchange_order_id="ex2",
            symbol="ETH/USDT", side="SELL", price=Decimal("3000"),
            quantity=Decimal("1.0"),
        )
        mgr.add_fill(f1)
        mgr.add_fill(f2)
        mgr.add_fill(f3)
        fills = mgr.get_fills("o1")
        assert len(fills) == 2
