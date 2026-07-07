"""Order command factories.

Translates strategy Signals into ExecutionCommands
that the execution layer can process.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from ulid import ULID

from crypto_trader.application.execution.base import (
    ExecutionCommand,
    OrderCommandType,
)
from crypto_trader.application.strategy.base import (
    Signal,
    TradingDecision,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderType,
    TimeInForce,
)

# Default order type when signal doesn't specify one
_DEFAULT_ORDER_TYPE: Any = OrderType.MARKET
_DEFAULT_TIME_IN_FORCE: Any = TimeInForce.GTC


class CommandFactory:
    """Factory for creating execution commands from signals."""

    @staticmethod
    def from_signal(
        signal: Signal,
        *,
        quantity: Decimal | None = None,
        price: Decimal | None = None,
        order_type: Any = None,
        time_in_force: Any = None,
        client_order_id: str | None = None,
        parent_command_id: str | None = None,
    ) -> ExecutionCommand:
        """Convert a strategy signal to an execution command.

        Maps TradingDecision to OrderSide + OrderCommandType:

          ENTRY_LONG  → BUY   CREATE
          ENTRY_SHORT → SELL  CREATE
          EXIT_LONG   → SELL  CLOSE_POSITION (or CREATE for reduce)
          EXIT_SHORT  → BUY   CLOSE_POSITION (or CREATE for reduce)
          HOLD        → raises ValueError
        """
        side, cmd_type = CommandFactory._resolve_decision(signal.decision)

        return ExecutionCommand(
            command_id=str(ULID()),
            command_type=cmd_type,
            signal=signal,
            exchange=signal.exchange,
            symbol=signal.symbol,
            side=side,
            order_type=order_type or _DEFAULT_ORDER_TYPE,
            quantity=quantity or signal.quantity or Decimal("0"),
            price=price or signal.price,
            stop_price=None,
            time_in_force=time_in_force or _DEFAULT_TIME_IN_FORCE,
            client_order_id=client_order_id or str(ULID()),
            strategy_id=signal.strategy,
            parent_command_id=parent_command_id,
            timestamp=signal.timestamp,
        )

    @staticmethod
    def create_cancel(
        command_id: str,
        exchange: str,
        symbol: str,
        parent_command_id: str | None = None,
    ) -> ExecutionCommand:
        """Build a CANCEL command referencing an existing order."""
        return ExecutionCommand(
            command_id=str(ULID()),
            command_type=OrderCommandType.CANCEL,
            signal=None,
            exchange=exchange,
            symbol=symbol,
            side=None,
            order_type=None,
            quantity=Decimal("0"),
            parent_command_id=parent_command_id,
            timestamp=datetime.now(timezone.utc),
        )

    @staticmethod
    def create_modify(
        command_id: str,
        exchange: str,
        symbol: str,
        side: Any,
        quantity: Decimal,
        price: Decimal | None = None,
        parent_command_id: str | None = None,
    ) -> ExecutionCommand:
        """Build a MODIFY command for an existing order."""
        return ExecutionCommand(
            command_id=str(ULID()),
            command_type=OrderCommandType.MODIFY,
            signal=None,
            exchange=exchange,
            symbol=symbol,
            side=side,
            order_type=None,
            quantity=quantity,
            price=price,
            parent_command_id=parent_command_id,
            timestamp=datetime.now(timezone.utc),
        )

    @staticmethod
    def _resolve_decision(
        decision: TradingDecision,
    ) -> tuple[Any, OrderCommandType]:
        """Map TradingDecision → (OrderSide, OrderCommandType)."""
        mapping = {
            TradingDecision.ENTRY_LONG: (OrderSide.BUY, OrderCommandType.CREATE),
            TradingDecision.ENTRY_SHORT: (OrderSide.SELL, OrderCommandType.CREATE),
            TradingDecision.EXIT_LONG: (OrderSide.SELL, OrderCommandType.CLOSE_POSITION),
            TradingDecision.EXIT_SHORT: (OrderSide.BUY, OrderCommandType.CLOSE_POSITION),
        }
        result = mapping.get(decision)
        if result is None:
            raise ValueError(f"Cannot create command for decision: {decision}")
        return result
