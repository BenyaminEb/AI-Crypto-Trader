"""Tests for execution validator."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.execution.base import (
    ExecutionCommand,
    ExecutionOrder,
    ExecutionState,
    OrderCommandType,
)
from crypto_trader.application.execution.execution_validator import (
    ExecutionValidator,
)
from crypto_trader.domain.trading.value_objects import OrderType


def _make_cmd(
    symbol: str = "BTC/USDT",
    quantity: Decimal = Decimal("0.1"),
    order_type: OrderType = OrderType.MARKET,
    price: Decimal | None = None,
    stop_price: Decimal | None = None,
    cmd_type: OrderCommandType = OrderCommandType.CREATE,
) -> ExecutionCommand:
    return ExecutionCommand(
        command_id="cmd-1",
        command_type=cmd_type,
        signal=None,
        exchange="binance",
        symbol=symbol,
        side="BUY",
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )


class TestValidateCommand:
    def test_empty_symbol_returns_error(self) -> None:
        cmd = _make_cmd(symbol="")
        errors = ExecutionValidator.validate_command(cmd)
        assert "Symbol required" in errors

    def test_zero_quantity_returns_error(self) -> None:
        cmd = _make_cmd(quantity=Decimal("0"))
        errors = ExecutionValidator.validate_command(cmd)
        assert "Quantity must be positive" in errors

    def test_negative_quantity_returns_error(self) -> None:
        cmd = _make_cmd(quantity=Decimal("-1"))
        errors = ExecutionValidator.validate_command(cmd)
        assert "Quantity must be positive" in errors

    def test_limit_order_no_price_error(self) -> None:
        cmd = _make_cmd(order_type=OrderType.LIMIT, price=None)
        errors = ExecutionValidator.validate_command(cmd)
        assert "Limit price required for LIMIT orders" in errors

    def test_limit_order_with_price_ok(self) -> None:
        cmd = _make_cmd(
            order_type=OrderType.LIMIT, price=Decimal("50000")
        )
        errors = ExecutionValidator.validate_command(cmd)
        assert errors == []

    def test_stop_loss_no_stop_price_error(self) -> None:
        cmd = _make_cmd(order_type=OrderType.STOP_LOSS, stop_price=None)
        errors = ExecutionValidator.validate_command(cmd)
        assert "Stop price required for STOP_LOSS orders" in errors

    def test_stop_loss_with_stop_price_ok(self) -> None:
        cmd = _make_cmd(
            order_type=OrderType.STOP_LOSS, stop_price=Decimal("45000")
        )
        errors = ExecutionValidator.validate_command(cmd)
        assert errors == []

    def test_stop_loss_limit_no_price_error(self) -> None:
        cmd = _make_cmd(
            order_type=OrderType.STOP_LOSS_LIMIT, price=None
        )
        errors = ExecutionValidator.validate_command(cmd)
        assert "Limit price required for STOP_LOSS_LIMIT orders" in errors

    def test_market_order_ok_no_price(self) -> None:
        cmd = _make_cmd(
            order_type=OrderType.MARKET, price=None, stop_price=None
        )
        errors = ExecutionValidator.validate_command(cmd)
        assert errors == []


class TestValidateCancel:
    def test_none_order_error(self) -> None:
        errors = ExecutionValidator.validate_cancel("ord-1", None)
        assert errors == ["Order not found: ord-1"]

    def test_terminal_order_error(self) -> None:
        order = _make_terminal_order(ExecutionState.FILLED)
        errors = ExecutionValidator.validate_cancel("ord-1", order)
        assert any("Cannot cancel terminal order" in e for e in errors)

    def test_non_terminal_order_ok(self) -> None:
        order = _make_terminal_order(ExecutionState.PENDING)
        errors = ExecutionValidator.validate_cancel("ord-1", order)
        assert errors == []


def _make_terminal_order(state: ExecutionState) -> ExecutionOrder:
    ts = datetime.now(timezone.utc)
    return ExecutionOrder(
        order_id="ord-1",
        exchange_order_id=None,
        exchange="binance",
        symbol="BTC/USDT",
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
        client_order_id=None,
        strategy_id=None,
        parent_order_id=None,
        child_order_ids=(),
        created_at=ts,
        updated_at=ts,
        execution_latency_ms=0.0,
    )
