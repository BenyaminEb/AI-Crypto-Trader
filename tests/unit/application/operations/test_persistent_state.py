"""Tests for PersistentExecutionState, StartupRecovery, ExecutionReconciliation."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.execution.base import (
    ExecutionOrder,
    ExecutionState,
    PositionRecord,
)
from crypto_trader.application.operations.persistent_state import (
    ExecutionReconciliation,
    PersistentExecutionState,
    StartupRecovery,
)


def _make_order(order_id: str = "ord-1") -> ExecutionOrder:
    ts = datetime.now(timezone.utc)
    return ExecutionOrder(
        order_id=order_id,
        exchange_order_id=None,
        exchange="binance",
        symbol="BTC/USDT",
        side="BUY",
        order_type="MARKET",
        quantity=Decimal("0.1"),
        price=None,
        stop_price=None,
        time_in_force="GTC",
        state=ExecutionState.PENDING,
        filled_quantity=Decimal("0"),
        remaining_quantity=Decimal("0.1"),
        average_fill_price=None,
        cumulative_commission=Decimal("0"),
        realized_pnl=Decimal("0"),
        unrealized_pnl=Decimal("0"),
        fills=(),
        client_order_id=None,
        strategy_id=None,
        parent_order_id=None,
        child_order_ids=(),
        created_at=ts,
        updated_at=ts,
        execution_latency_ms=0.0,
    )


def _make_position() -> PositionRecord:
    ts = datetime.now(timezone.utc)
    return PositionRecord(
        position_id="pos-1",
        symbol="BTC/USDT",
        exchange="binance",
        side="LONG",
        quantity=Decimal("0.5"),
        average_price=Decimal("50000"),
        realized_pnl=Decimal("0"),
        unrealized_pnl=Decimal("0"),
        open_time=ts,
    )


class TestPersistentExecutionState:
    def test_save_and_get_orders(self) -> None:
        state = PersistentExecutionState()
        order = _make_order()
        state.save_order(order)
        orders = state.get_orders()
        assert len(orders) == 1
        assert orders[0].order_id == "ord-1"

    def test_save_and_get_positions(self) -> None:
        state = PersistentExecutionState()
        pos = _make_position()
        state.save_position(pos)
        positions = state.get_positions()
        assert len(positions) == 1
        assert positions[0].position_id == "pos-1"

    def test_clear_resets_state(self) -> None:
        state = PersistentExecutionState()
        state.save_order(_make_order())
        state.save_position(_make_position())
        state.clear()
        assert state.get_orders() == []
        assert state.get_positions() == []

    def test_empty_initial(self) -> None:
        state = PersistentExecutionState()
        assert state.get_orders() == []
        assert state.get_positions() == []


class TestStartupRecovery:
    @pytest.mark.asyncio
    async def test_recover_returns_summary(self) -> None:
        state = PersistentExecutionState()
        state.save_order(_make_order())
        state.save_position(_make_position())

        engine = MagicMock()
        recovery = StartupRecovery(state, engine)
        result = await recovery.recover()
        assert result["recovered_orders"] == 1
        assert result["recovered_positions"] == 1
        assert result["status"] == "completed"

    @pytest.mark.asyncio
    async def test_recover_empty(self) -> None:
        state = PersistentExecutionState()
        recovery = StartupRecovery(state, MagicMock())
        result = await recovery.recover()
        assert result["recovered_orders"] == 0
        assert result["recovered_positions"] == 0


class TestExecutionReconciliation:
    @pytest.mark.asyncio
    async def test_reconcile_returns_result(self) -> None:
        engine = MagicMock()
        client = MagicMock()
        reconciliation = ExecutionReconciliation(engine, client)
        result = await reconciliation.reconcile()
        assert result["status"] == "completed"
        assert result["discrepancies"] == []
        assert result["orders_checked"] == 0
        assert result["positions_checked"] == 0
