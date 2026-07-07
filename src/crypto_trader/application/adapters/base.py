"""Base exchange execution client.

ExchangeExecutionClient wraps a BaseExchangeAdapter (infra)
behind the BaseExecutionClient interface (application layer).
All exchange-specific adapters inherit from this.
"""
from __future__ import annotations

import abc
from decimal import Decimal
from typing import Any

from crypto_trader.application.execution.base import (
    AccountBalance,
    ExecutionCommand,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.application.execution.execution_client import (
    BaseExecutionClient,
)
# Bridge import — adapters connect application to infrastructure
from crypto_trader.infrastructure.exchange.base import (
    BaseExchangeAdapter,
    ExchangeOrderRequest,
)


class ExchangeExecutionClient(BaseExecutionClient, abc.ABC):
    """Base for all exchange-specific execution clients.

    Wraps BaseExchangeAdapter for order placement while
    implementing the BaseExecutionClient interface.

    Subclasses only need to define:
        @property
        def name(self) -> str: ...
        @property
        def mode(self) -> ExecutionMode: ...
    """

    def __init__(self, exchange_adapter: BaseExchangeAdapter) -> None:
        self._adapter = exchange_adapter

    # ── Subclass hooks ────────────────────────────────────────────

    @property
    @abc.abstractmethod
    def name(self) -> str: ...

    @property
    @abc.abstractmethod
    def mode(self) -> ExecutionMode: ...

    # ── Execution interface ───────────────────────────────────────

    async def submit_order(self, cmd: ExecutionCommand) -> ExecutionOrder:
        """Convert ExecutionCommand -> ExchangeOrderRequest -> place -> ExecutionOrder."""
        request = ExchangeOrderRequest(
            symbol=cmd.symbol,
            side=cmd.side.value if hasattr(cmd.side, "value") else str(cmd.side),
            order_type=(
                cmd.order_type.value
                if hasattr(cmd.order_type, "value")
                else str(cmd.order_type)
            ),
            quantity=cmd.quantity,
            price=cmd.price,
            stop_price=cmd.stop_price,
            time_in_force=(
                cmd.time_in_force.value
                if hasattr(cmd.time_in_force, "value")
                else "GTC"
            ),
            client_order_id=cmd.client_order_id,
        )

        response = await self._adapter.place_order(request)

        return ExecutionOrder(
            order_id=cmd.command_id,
            exchange_order_id=response.exchange_order_id,
            exchange=cmd.exchange,
            symbol=cmd.symbol,
            side=cmd.side,
            order_type=cmd.order_type,
            quantity=cmd.quantity,
            price=cmd.price,
            stop_price=cmd.stop_price,
            time_in_force=cmd.time_in_force,
            state=_map_state(response.status),
            filled_quantity=response.filled_quantity,
            remaining_quantity=response.remaining_quantity,
            average_fill_price=response.price,
            cumulative_commission=response.commission,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=cmd.client_order_id,
            strategy_id=cmd.strategy_id,
            parent_order_id=cmd.parent_command_id,
            child_order_ids=(),
            created_at=cmd.timestamp,
            updated_at=response.received_at,
            execution_latency_ms=0.0,
        )

    async def cancel_order(
        self, order_id: str, exchange_order_id: str
    ) -> ExecutionOrder:
        """Cancel order via adapter and return current state."""
        result = await self._adapter.cancel_order(
            symbol="", exchange_order_id=exchange_order_id
        )
        # Return a minimal ExecutionOrder marking it cancelled
        return ExecutionOrder(
            order_id=order_id,
            exchange_order_id=exchange_order_id,
            exchange=self.name,
            symbol=result.get("symbol", ""),
            side="",  # placeholder
            order_type="",  # placeholder
            quantity=Decimal("0"),
            price=None,
            stop_price=None,
            time_in_force="GTC",
            state=ExecutionState.CANCELLED,
            filled_quantity=Decimal("0"),
            remaining_quantity=Decimal("0"),
            average_fill_price=None,
            cumulative_commission=Decimal("0"),
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=None,
            strategy_id=None,
            parent_order_id=None,
            child_order_ids=(),
            created_at=result.get("received_at"),
            updated_at=result.get("received_at"),
            execution_latency_ms=0.0,
        )

    async def get_order_status(self, order_id: str) -> ExecutionOrder:
        """Fetch order status from exchange via adapter."""
        response = await self._adapter.get_order_status(
            symbol="", exchange_order_id=order_id
        )
        return ExecutionOrder(
            order_id=order_id,
            exchange_order_id=response.exchange_order_id,
            exchange=self.name,
            symbol=response.symbol,
            side=response.side,
            order_type=response.order_type,
            quantity=Decimal("0"),
            price=response.price,
            stop_price=response.stop_price,
            time_in_force="GTC",
            state=_map_state(response.status),
            filled_quantity=response.filled_quantity,
            remaining_quantity=response.remaining_quantity,
            average_fill_price=response.price,
            cumulative_commission=response.commission,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=None,
            strategy_id=None,
            parent_order_id=None,
            child_order_ids=(),
            created_at=response.received_at,
            updated_at=response.received_at,
            execution_latency_ms=0.0,
        )

    async def get_balances(self) -> dict[str, AccountBalance]:
        """Fetch all balances from exchange via adapter."""
        balances = await self._adapter.fetch_balance()
        return {
            b.asset: AccountBalance(
                asset=b.asset,
                free=b.free,
                locked=b.locked,
                total=b.total,
            )
            for b in balances
        }

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(adapter={self._adapter.name})"


def _map_state(status: str) -> ExecutionState:
    """Map exchange order status string to ExecutionState."""
    mapping: dict[str, ExecutionState] = {
        "NEW": ExecutionState.ACKNOWLEDGED,
        "PARTIALLY_FILLED": ExecutionState.PARTIALLY_FILLED,
        "FILLED": ExecutionState.FILLED,
        "CANCELED": ExecutionState.CANCELLED,
        "CANCELLED": ExecutionState.CANCELLED,
        "EXPIRED": ExecutionState.EXPIRED,
        "REJECTED": ExecutionState.REJECTED,
        "PENDING": ExecutionState.PENDING,
    }
    return mapping.get(status.upper(), ExecutionState.PENDING)
