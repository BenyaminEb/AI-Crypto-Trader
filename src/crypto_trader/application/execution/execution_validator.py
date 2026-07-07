"""Validates execution commands before routing to exchange client.

Runs basic structural checks — symbol present, quantity positive,
price present when required. Additional domain validation
(decimal precision, min notional, risk checks) lives upstream
in the RiskEngine.
"""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.execution.base import (
    ExecutionCommand,
    ExecutionOrder,
)
from crypto_trader.application.execution.execution_state import (
    ExecutionStateMachine,
)
from crypto_trader.domain.trading.value_objects import OrderType


class ExecutionValidator:
    """Validates execution commands before they reach a client.

    All methods return a list of error strings. Empty list = valid.
    """

    @staticmethod
    def validate_command(cmd: ExecutionCommand) -> list[str]:
        """Validate an order creation / modification command."""
        errors: list[str] = []

        if not cmd.symbol:
            errors.append("Symbol required")

        if cmd.quantity <= Decimal("0"):
            errors.append("Quantity must be positive")

        if cmd.order_type == OrderType.LIMIT and (
            cmd.price is None or cmd.price <= Decimal("0")
        ):
            errors.append("Limit price required for LIMIT orders")

        if cmd.order_type == OrderType.STOP_LOSS_LIMIT and (
            cmd.price is None or cmd.price <= Decimal("0")
        ):
            errors.append("Limit price required for STOP_LOSS_LIMIT orders")

        if cmd.order_type == OrderType.STOP_LOSS and (
            cmd.stop_price is None or cmd.stop_price <= Decimal("0")
        ):
            errors.append("Stop price required for STOP_LOSS orders")

        if cmd.command_type is None:
            errors.append("Command type required")

        return errors

    @staticmethod
    def validate_cancel(
        order_id: str,
        order: ExecutionOrder | None,
    ) -> list[str]:
        """Validate a cancel request against the tracked order."""
        errors: list[str] = []

        if order is None:
            errors.append(f"Order not found: {order_id}")
            return errors

        if ExecutionStateMachine.is_terminal(order.state):
            errors.append(
                f"Cannot cancel terminal order: {order.state.value}"
            )

        return errors
