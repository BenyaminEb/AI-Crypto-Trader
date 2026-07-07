"""Execution engine — orchestrates the full order lifecycle.

Entry point for the execution layer. Accepts signals, converts
to commands, validates, routes, tracks, and reports.
"""

from __future__ import annotations

import logging
import time
from decimal import Decimal
from typing import Any

from ulid import ULID

from crypto_trader.application.execution.base import (
    AccountBalance,
    ExecutionCommand,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.application.execution.commands import CommandFactory
from crypto_trader.application.execution.execution_client import (
    BaseExecutionClient,
    ExecutionClientFactory,
)
from crypto_trader.application.execution.execution_health import ExecutionHealth
from crypto_trader.application.execution.execution_metrics import ExecutionMetrics
from crypto_trader.application.execution.execution_session import ExecutionSession
from crypto_trader.application.execution.execution_state import (
    ExecutionStateMachine,
)
from crypto_trader.application.execution.execution_validator import ExecutionValidator
from crypto_trader.application.execution.order_manager import OrderManager
from crypto_trader.application.execution.position_manager import PositionManager
from crypto_trader.application.execution.router import ExecutionRouter
from crypto_trader.application.strategy.base import Signal
from crypto_trader.domain.trading.value_objects import OrderStatus, PositionSide

logger = logging.getLogger("crypto_trader.execution.engine")


class ExecutionEngine:
    """Main orchestrator for the execution layer.

    Composes router, validators, state machine, order/position
    managers, metrics, and health monitoring.
    """

    def __init__(
        self,
        router: ExecutionRouter,
        order_manager: OrderManager | None = None,
        position_manager: PositionManager | None = None,
        validator: ExecutionValidator | None = None,
        metrics: ExecutionMetrics | None = None,
        health: ExecutionHealth | None = None,
        state_machine: type[ExecutionStateMachine] | None = None,
    ) -> None:
        self._router = router
        self._order_manager = order_manager or OrderManager()
        self._position_manager = position_manager or PositionManager()
        self._validator = validator or ExecutionValidator()
        self._metrics = metrics or ExecutionMetrics()
        self._health = health or ExecutionHealth()
        self._state_machine = state_machine or ExecutionStateMachine
        self._sessions: dict[str, ExecutionSession] = {}

    # ── Properties ──────────────────────────────────────────────

    @property
    def order_manager(self) -> OrderManager:
        return self._order_manager

    @property
    def position_manager(self) -> PositionManager:
        return self._position_manager

    @property
    def router(self) -> ExecutionRouter:
        return self._router

    @property
    def metrics(self) -> ExecutionMetrics:
        return self._metrics

    @property
    def health(self) -> ExecutionHealth:
        return self._health

    # ── Core operations ─────────────────────────────────────────

    async def execute_signal(
        self,
        signal: Signal,
        mode: ExecutionMode = ExecutionMode.PAPER,
    ) -> ExecutionOrder:
        """Convert signal -> validate -> route -> track -> return.

        Full pipeline:
          1. Signal -> Command (via CommandFactory)
          2. Validate command
          3. Route to client
          4. Track in OrderManager
          5. Record metrics
          6. Return ExecutionOrder
        """
        start_time = time.monotonic()

        # 1. Signal -> Command
        cmd = CommandFactory.from_signal(signal)

        # 2. Validate
        errors = self._validator.validate_command(cmd)
        if errors:
            raise ValueError(f"Command validation failed: {'; '.join(errors)}")

        # 3. Set execution mode on command for router
        object.__setattr__(cmd, "_execution_mode", mode)

        # 4. Route to client
        client = self._router.get_client(mode)
        execution_order = await client.submit_order(cmd)

        # 5. Track
        self._order_manager.add_order(execution_order)

        # 6. Update position if filled
        if execution_order.state in (
            ExecutionState.FILLED,
            ExecutionState.PARTIALLY_FILLED,
        ):
            self._update_position_from_order(execution_order)

        # 7. Metrics
        latency = (time.monotonic() - start_time) * 1000
        self._metrics.record_order_latency(latency)
        if execution_order.filled_quantity > Decimal("0"):
            self._metrics.record_fill(execution_order.filled_quantity)

        logger.debug(
            "Executed signal %s -> order %s (latency=%.2fms)",
            signal.strategy, execution_order.order_id, latency,
        )

        return execution_order

    async def cancel_order(self, order_id: str) -> ExecutionOrder:
        """Cancel an order by execution-layer ID."""
        order = self._order_manager.get_order(order_id)
        errors = self._validator.validate_cancel(order_id, order)
        if errors:
            raise ValueError(f"Cannot cancel: {'; '.join(errors)}")

        if order is None:
            raise ValueError(f"Order not found: {order_id}")

        exchange_order_id = order.exchange_order_id or order_id
        # Default to PAPER mode for cancellations
        client = self._router.get_client(ExecutionMode.PAPER)

        cancelled = await client.cancel_order(order_id, exchange_order_id)

        self._state_machine.assert_transition(
            order.state, ExecutionState.CANCELLED
        )

        self._order_manager.update_order(
            order_id,
            state=ExecutionState.CANCELLED,
            remaining_quantity=Decimal("0"),
            updated_at=cancelled.updated_at,
        )

        return cancelled

    async def get_order(self, order_id: str) -> ExecutionOrder | None:
        """Look up an order by ID."""
        return self._order_manager.get_order(order_id)

    async def get_position(
        self, symbol: str, exchange: str
    ) -> Any | None:
        """Get current position for a symbol."""
        return self._position_manager.get_position(symbol, exchange)

    async def get_balances(self) -> dict[str, AccountBalance]:
        """Get balances from the active client."""
        client = self._router.get_client(ExecutionMode.PAPER)
        return await client.get_balances()

    # ── Session management ──────────────────────────────────────

    def create_session(
        self, exchange: str, mode: ExecutionMode
    ) -> ExecutionSession:
        """Create and register a new execution session."""
        session = ExecutionSession(
            session_id=str(ULID()),
            exchange=exchange,
            mode=mode,
        )
        self._sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> ExecutionSession | None:
        """Get a session by ID."""
        return self._sessions.get(session_id)

    def list_sessions(self) -> list[ExecutionSession]:
        """List all sessions."""
        return list(self._sessions.values())

    # ── Status ──────────────────────────────────────────────────

    def status(self) -> dict[str, Any]:
        """Return engine status snapshot."""
        return {
            "order_count": self._order_manager.get_order_count(),
            "fill_count": self._order_manager.get_fill_count(),
            "open_positions": len(self._position_manager.get_all_positions()),
            "session_count": len(self._sessions),
            "metrics": self._metrics.summary(),
        }

    # ── Internal helpers ────────────────────────────────────────

    def _update_position_from_order(
        self, order: ExecutionOrder
    ) -> None:
        """Update position tracking based on a filled order."""
        side = (
            PositionSide.LONG
            if order.side.value == "BUY"
            else PositionSide.SHORT
        )

        # If position already closed by a prior signal in same tick, skip
        try:
            existing = self._position_manager.get_position(
                order.symbol, order.exchange
            )
        except KeyError:
            logger.debug("Position %s:%s already closed, skipping", order.exchange, order.symbol)
            return

        if existing is None:
            self._position_manager.open_position(
                symbol=order.symbol,
                exchange=order.exchange,
                side=side,
                quantity=order.filled_quantity,
                price=order.average_fill_price or Decimal("0"),
            )
        else:
            # Reduce opposite-side positions or add to same-side
            try:
                if existing.side == side:
                    self._position_manager.reduce_position(
                        symbol=order.symbol,
                        exchange=order.exchange,
                        side=side,
                        reduce_qty=order.filled_quantity,
                        price=order.average_fill_price or Decimal("0"),
                    )
                else:
                    # Closing trade — reduce existing position
                    remaining = existing.quantity - order.filled_quantity
                    if remaining <= Decimal("0"):
                        self._position_manager.close_position(
                            symbol=order.symbol,
                            exchange=order.exchange,
                            side=side,
                            price=order.average_fill_price or Decimal("0"),
                        )
                    else:
                        self._position_manager.reduce_position(
                            symbol=order.symbol,
                            exchange=order.exchange,
                            side=side,
                            reduce_qty=order.filled_quantity,
                            price=order.average_fill_price or Decimal("0"),
                        )
            except KeyError:
                logger.debug("Position %s:%s already closed, skipping", order.exchange, order.symbol)
