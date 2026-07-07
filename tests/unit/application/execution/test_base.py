"""Tests for execution base DTOs and enums."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.execution.base import (
    AccountBalance,
    AccountState,
    ExecutionCommand,
    ExecutionFill,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
    OrderCommandType,
    PositionRecord,
)


class TestExecutionMode:
    def test_values(self) -> None:
        assert ExecutionMode.PAPER.value == "paper"
        assert ExecutionMode.SANDBOX.value == "sandbox"
        assert ExecutionMode.LIVE.value == "live"

    def test_members(self) -> None:
        assert set(ExecutionMode.__members__) == {"PAPER", "SANDBOX", "LIVE"}


class TestOrderCommandType:
    def test_values(self) -> None:
        assert OrderCommandType.CREATE.value == "CREATE"
        assert OrderCommandType.CANCEL.value == "CANCEL"
        assert OrderCommandType.MODIFY.value == "MODIFY"
        assert OrderCommandType.CLOSE_POSITION.value == "CLOSE_POSITION"

    def test_members(self) -> None:
        assert set(OrderCommandType.__members__) == {
            "CREATE", "CANCEL", "MODIFY", "CLOSE_POSITION"
        }


class TestExecutionState:
    def test_values(self) -> None:
        assert ExecutionState.PENDING.value == "PENDING"
        assert ExecutionState.VALIDATED.value == "VALIDATED"
        assert ExecutionState.ROUTED.value == "ROUTED"
        assert ExecutionState.ACKNOWLEDGED.value == "ACKNOWLEDGED"
        assert ExecutionState.PARTIALLY_FILLED.value == "PARTIALLY_FILLED"
        assert ExecutionState.FILLED.value == "FILLED"
        assert ExecutionState.CANCELLED.value == "CANCELLED"
        assert ExecutionState.EXPIRED.value == "EXPIRED"
        assert ExecutionState.REJECTED.value == "REJECTED"
        assert ExecutionState.FAILED.value == "FAILED"

    def test_members(self) -> None:
        assert set(ExecutionState.__members__) == {
            "PENDING", "VALIDATED", "ROUTED", "ACKNOWLEDGED",
            "PARTIALLY_FILLED", "FILLED", "CANCELLED", "EXPIRED",
            "REJECTED", "FAILED",
        }


class TestExecutionCommand:
    def test_construction_with_defaults(self) -> None:
        cmd = ExecutionCommand(
            command_id="cmd-1",
            command_type=OrderCommandType.CREATE,
            signal=None,
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.1"),
        )
        assert cmd.command_id == "cmd-1"
        assert cmd.command_type == OrderCommandType.CREATE
        assert cmd.exchange == "binance"
        assert cmd.symbol == "BTC/USDT"
        assert cmd.quantity == Decimal("0.1")
        assert cmd.price is None
        assert cmd.stop_price is None
        assert cmd.time_in_force is None
        assert cmd.client_order_id is None
        assert cmd.strategy_id is None
        assert cmd.parent_command_id is None
        assert isinstance(cmd.timestamp, datetime)

    def test_immutability(self) -> None:
        cmd = ExecutionCommand(
            command_id="cmd-1",
            command_type=OrderCommandType.CREATE,
            signal=None,
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.1"),
        )
        with pytest.raises(AttributeError):
            cmd.symbol = "ETH/USDT"  # type: ignore[misc]

    def test_all_fields(self) -> None:
        ts = datetime.now(timezone.utc)
        cmd = ExecutionCommand(
            command_id="cmd-1",
            command_type=OrderCommandType.CANCEL,
            signal="sig",
            exchange="kraken",
            symbol="ETH/USDT",
            side="SELL",
            order_type="LIMIT",
            quantity=Decimal("1.0"),
            price=Decimal("2000"),
            stop_price=Decimal("1900"),
            time_in_force="GTC",
            client_order_id="client-1",
            strategy_id="strat-1",
            parent_command_id="parent-1",
            timestamp=ts,
        )
        assert cmd.command_id == "cmd-1"
        assert cmd.price == Decimal("2000")
        assert cmd.stop_price == Decimal("1900")
        assert cmd.client_order_id == "client-1"
        assert cmd.strategy_id == "strat-1"
        assert cmd.parent_command_id == "parent-1"
        assert cmd.timestamp == ts


class TestExecutionFill:
    def test_all_fields(self) -> None:
        ts = datetime.now(timezone.utc)
        fill = ExecutionFill(
            fill_id="fill-1",
            order_id="order-1",
            exchange_order_id="ex-1",
            symbol="BTC/USDT",
            side="BUY",
            price=Decimal("50000"),
            quantity=Decimal("0.1"),
            commission=Decimal("0.001"),
            commission_asset="BTC",
            realized_pnl=Decimal("100"),
            fill_time=ts,
            extra={"fee_rate": 0.001},
        )
        assert fill.fill_id == "fill-1"
        assert fill.commission == Decimal("0.001")
        assert fill.commission_asset == "BTC"
        assert fill.realized_pnl == Decimal("100")
        assert fill.fill_time == ts
        assert fill.extra == {"fee_rate": 0.001}

    def test_defaults(self) -> None:
        fill = ExecutionFill(
            fill_id="f1",
            order_id="o1",
            exchange_order_id="ex1",
            symbol="ETH/USDT",
            side="SELL",
            price=Decimal("3000"),
            quantity=Decimal("0.5"),
        )
        assert fill.commission == Decimal("0")
        assert fill.commission_asset == ""
        assert fill.realized_pnl == Decimal("0")
        assert isinstance(fill.fill_time, datetime)
        assert fill.extra == {}


class TestExecutionOrder:
    def test_all_fields(self) -> None:
        ts = datetime.now(timezone.utc)
        order = ExecutionOrder(
            order_id="ord-1",
            exchange_order_id="ex-ord-1",
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.5"),
            price=Decimal("50000"),
            stop_price=None,
            time_in_force="GTC",
            state=ExecutionState.PENDING,
            filled_quantity=Decimal("0"),
            remaining_quantity=Decimal("0.5"),
            average_fill_price=None,
            cumulative_commission=Decimal("0"),
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id="client-1",
            strategy_id="strat-1",
            parent_order_id=None,
            child_order_ids=(),
            created_at=ts,
            updated_at=ts,
            execution_latency_ms=1.5,
        )
        assert order.order_id == "ord-1"
        assert order.state == ExecutionState.PENDING
        assert order.execution_latency_ms == 1.5

    def test_immutability(self) -> None:
        ts = datetime.now(timezone.utc)
        order = ExecutionOrder(
            order_id="ord-1",
            exchange_order_id="ex-1",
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
        with pytest.raises(AttributeError):
            order.state = ExecutionState.FILLED  # type: ignore[misc]


class TestPositionRecord:
    def test_all_fields(self) -> None:
        ts = datetime.now(timezone.utc)
        pos = PositionRecord(
            position_id="pos-1",
            symbol="BTC/USDT",
            exchange="binance",
            side="LONG",
            quantity=Decimal("0.5"),
            average_price=Decimal("50000"),
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("100"),
            open_time=ts,
        )
        assert pos.position_id == "pos-1"
        assert pos.close_time is None

    def test_close_time_defaults_to_none(self) -> None:
        ts = datetime.now(timezone.utc)
        pos = PositionRecord(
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
        assert pos.close_time is None

    def test_with_close_time(self) -> None:
        ts = datetime.now(timezone.utc)
        pos = PositionRecord(
            position_id="pos-1",
            symbol="BTC/USDT",
            exchange="binance",
            side="LONG",
            quantity=Decimal("0"),
            average_price=Decimal("50000"),
            realized_pnl=Decimal("500"),
            unrealized_pnl=Decimal("0"),
            open_time=ts,
            close_time=ts,
            status="CLOSED",
        )
        assert pos.close_time == ts
        assert pos.status == "CLOSED"


class TestAccountBalance:
    def test_all_fields(self) -> None:
        bal = AccountBalance(
            asset="BTC",
            free=Decimal("1.0"),
            locked=Decimal("0.5"),
            total=Decimal("1.5"),
        )
        assert bal.asset == "BTC"
        assert bal.free == Decimal("1.0")
        assert bal.locked == Decimal("0.5")
        assert bal.total == Decimal("1.5")

    def test_frozen(self) -> None:
        bal = AccountBalance(asset="ETH", free=Decimal("10"), locked=Decimal("0"), total=Decimal("10"))
        with pytest.raises(AttributeError):
            bal.free = Decimal("5")  # type: ignore[misc]


class TestAccountState:
    def test_fields(self) -> None:
        state = AccountState(
            exchange="binance",
            margin_used=Decimal("100"),
            unrealized_pnl=Decimal("50"),
            realized_pnl=Decimal("200"),
            total_equity=Decimal("10000"),
        )
        assert state.exchange == "binance"
        assert state.margin_used == Decimal("100")
        assert state.total_equity == Decimal("10000")

    def test_default_balances_factory(self) -> None:
        state = AccountState(exchange="kraken")
        assert state.balances == {}

    def test_mutable(self) -> None:
        state = AccountState(exchange="binance")
        state.total_equity = Decimal("5000")
        assert state.total_equity == Decimal("5000")
        state.balances["BTC"] = AccountBalance(
            asset="BTC", free=Decimal("1"), locked=Decimal("0"), total=Decimal("1")
        )
        assert len(state.balances) == 1
