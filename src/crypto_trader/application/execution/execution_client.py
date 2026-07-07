"""Execution clients — abstract interface, registry, factory, and implementations.

Follows the same Registry + Factory pattern as ExchangeRegistry/ExchangeFactory.
Each client wraps a specific execution backend:
  - PaperExecutionClient   -> PaperTradingEngine
  - SandboxExecutionClient -> exchange sandbox adapter
  - LiveExecutionClient    -> interface only (raises NotImplementedError)
"""

from __future__ import annotations

import abc
import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from ulid import ULID

from crypto_trader.application.execution.base import (
    AccountBalance,
    ExecutionCommand,
    ExecutionFill,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.domain.trading.value_objects import TimeInForce

logger = logging.getLogger("crypto_trader.execution.client")


# ────────────────────────────────────────────────────────────────
# Abstract base
# ────────────────────────────────────────────────────────────────


class BaseExecutionClient(abc.ABC):
    """Abstract execution client.

    Every execution backend (paper, sandbox, live) implements this.
    """

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Short identifier (e.g. 'paper', 'sandbox', 'binance')."""

    @property
    @abc.abstractmethod
    def mode(self) -> ExecutionMode:
        """Which environment this client connects to."""

    @abc.abstractmethod
    async def submit_order(self, cmd: ExecutionCommand) -> ExecutionOrder:
        """Submit an order and return the execution-layer record."""

    @abc.abstractmethod
    async def cancel_order(
        self, order_id: str, exchange_order_id: str
    ) -> ExecutionOrder:
        """Cancel an open order."""

    @abc.abstractmethod
    async def get_order_status(self, order_id: str) -> ExecutionOrder:
        """Fetch current order status from the backend."""

    @abc.abstractmethod
    async def get_balances(self) -> dict[str, AccountBalance]:
        """Fetch current account balances."""


# ────────────────────────────────────────────────────────────────
# Registry
# ────────────────────────────────────────────────────────────────


class ExecutionClientRegistry:
    """Catalogue of client classes, keyed by name."""

    def __init__(self) -> None:
        self._clients: dict[str, type[BaseExecutionClient]] = {}

    def register(self, name: str, client_cls: type[BaseExecutionClient]) -> None:
        """Register a client class."""
        normalised = name.strip().lower()
        if normalised in self._clients:
            logger.warning(
                "Overwriting client '%s' (%s) with %s",
                normalised,
                self._clients[normalised].__name__,
                client_cls.__name__,
            )
        self._clients[normalised] = client_cls
        logger.debug(
            "Registered execution client: %s -> %s",
            normalised,
            client_cls.__name__,
        )

    def get(self, name: str) -> type[BaseExecutionClient] | None:
        """Look up a client class by name."""
        return self._clients.get(name.strip().lower())

    def list(self) -> list[str]:
        """Return sorted list of registered client names."""
        return sorted(self._clients.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._clients

    def __len__(self) -> int:
        return len(self._clients)


# ────────────────────────────────────────────────────────────────
# Factory
# ────────────────────────────────────────────────────────────────


class ExecutionClientFactory:
    """Creates configured client instances from the registry."""

    def __init__(
        self, registry: ExecutionClientRegistry | None = None
    ) -> None:
        self._registry = registry if registry is not None else ExecutionClientRegistry()

    def create(self, name: str, **kwargs: Any) -> BaseExecutionClient:
        """Instantiate a client by name with keyword overrides."""
        client_cls = self._registry.get(name)
        if client_cls is None:
            raise ValueError(
                f"Unknown execution client '{name}'. "
                f"Available: {', '.join(self._registry.list()) or '(none)'}"
            )
        instance = client_cls(**kwargs)
        logger.debug("Created execution client: %s", instance)
        return instance

    def list_available(self) -> list[str]:
        """List all client names that can be instantiated."""
        return self._registry.list()


# ────────────────────────────────────────────────────────────────
# PaperExecutionClient  ->  PaperTradingEngine
# ────────────────────────────────────────────────────────────────


class PaperExecutionClient(BaseExecutionClient):
    """Wraps PaperTradingEngine for paper-mode execution."""

    def __init__(self, paper_engine: Any, order_manager: Any = None) -> None:
        self._engine = paper_engine
        self._order_manager = order_manager

    @property
    def name(self) -> str:
        return "paper"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.PAPER

    async def submit_order(self, cmd: ExecutionCommand) -> ExecutionOrder:
        """Convert command -> PaperOrder -> submit -> return ExecutionOrder."""
        from crypto_trader.application.paper_trading.models import PaperOrder

        paper_order = PaperOrder(
            order_id=str(ULID()),
            symbol=cmd.symbol,
            exchange=cmd.exchange,
            side=cmd.side,
            order_type=cmd.order_type,
            quantity=cmd.quantity,
            price=cmd.price,
            stop_price=cmd.stop_price,
            time_in_force=cmd.time_in_force or TimeInForce.GTC,
            client_order_id=cmd.client_order_id,
            strategy_id=cmd.strategy_id,
        )

        report = await self._engine.place_order(paper_order)

        order_id = str(ULID())
        now = report.execution_time
        state = self._paper_status_to_execution_state(report.status)

        return ExecutionOrder(
            order_id=order_id,
            exchange_order_id=paper_order.order_id,
            exchange=cmd.exchange,
            symbol=cmd.symbol,
            side=cmd.side,
            order_type=cmd.order_type,
            quantity=cmd.quantity,
            price=cmd.price,
            stop_price=cmd.stop_price,
            time_in_force=cmd.time_in_force or TimeInForce.GTC,
            state=state,
            filled_quantity=report.filled_quantity,
            remaining_quantity=report.remaining_quantity,
            average_fill_price=report.last_filled_price,
            cumulative_commission=report.cumulative_commission,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=cmd.client_order_id,
            strategy_id=cmd.strategy_id,
            parent_order_id=cmd.parent_command_id,
            child_order_ids=(),
            created_at=now,
            updated_at=now,
            execution_latency_ms=0.0,
        )

    async def cancel_order(
        self, order_id: str, exchange_order_id: str
    ) -> ExecutionOrder:
        report = await self._engine.cancel_order(exchange_order_id)
        if report is None:
            raise ValueError(
                f"Order not found in paper engine: {exchange_order_id}"
            )

        now = report.execution_time
        total_qty = report.filled_quantity + report.remaining_quantity
        return ExecutionOrder(
            order_id=order_id,
            exchange_order_id=exchange_order_id,
            exchange=report.exchange,
            symbol=report.symbol,
            side=report.side,
            order_type=report.order_type,
            quantity=total_qty,
            price=None,
            stop_price=None,
            time_in_force=TimeInForce.GTC,
            state=ExecutionState.CANCELLED,
            filled_quantity=report.filled_quantity,
            remaining_quantity=report.remaining_quantity,
            average_fill_price=report.last_filled_price,
            cumulative_commission=report.cumulative_commission,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=None,
            strategy_id=None,
            parent_order_id=None,
            child_order_ids=(),
            created_at=now,
            updated_at=now,
            execution_latency_ms=0.0,
        )

    async def get_order_status(self, order_id: str) -> ExecutionOrder:
        if self._order_manager is None:
            raise RuntimeError(
                "PaperExecutionClient needs order_manager for get_order_status"
            )
        order = self._order_manager.get_order(order_id)
        if order is None:
            order = self._order_manager.get_order_by_client_id(order_id)
        if order is None:
            raise ValueError(f"Order not found in order manager: {order_id}")
        return order

    async def get_balances(self) -> dict[str, AccountBalance]:
        account = self._engine.account
        return {
            asset: AccountBalance(
                asset=asset,
                free=balance,
                locked=Decimal("0"),
                total=balance,
            )
            for asset, balance in account.balances.items()
        }

    @staticmethod
    def _paper_status_to_execution_state(status: Any) -> ExecutionState:
        """Map PaperOrder OrderStatus -> execution ExecutionState."""
        from crypto_trader.domain.trading.value_objects import OrderStatus

        mapping = {
            OrderStatus.PENDING: ExecutionState.PENDING,
            OrderStatus.NEW: ExecutionState.PENDING,
            OrderStatus.PARTIALLY_FILLED: ExecutionState.PARTIALLY_FILLED,
            OrderStatus.FILLED: ExecutionState.FILLED,
            OrderStatus.CANCELLED: ExecutionState.CANCELLED,
            OrderStatus.REJECTED: ExecutionState.REJECTED,
            OrderStatus.EXPIRED: ExecutionState.EXPIRED,
        }
        return mapping.get(status, ExecutionState.PENDING)


# ────────────────────────────────────────────────────────────────
# SandboxExecutionClient  ->  exchange adapter (sandbox mode)
# ────────────────────────────────────────────────────────────────


class SandboxExecutionClient(BaseExecutionClient):
    """Wraps an exchange adapter running in sandbox/testnet mode."""

    def __init__(self, exchange_adapter: Any) -> None:
        self._adapter = exchange_adapter

    @property
    def name(self) -> str:
        return "sandbox"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX

    async def submit_order(self, cmd: ExecutionCommand) -> ExecutionOrder:
        from crypto_trader.infrastructure.exchange.base import ExchangeOrderRequest

        req = ExchangeOrderRequest(
            symbol=cmd.symbol,
            side=cmd.side.value if hasattr(cmd.side, "value") else str(cmd.side),
            order_type=cmd.order_type.value if hasattr(cmd.order_type, "value") else str(cmd.order_type),
            quantity=cmd.quantity,
            price=cmd.price,
            stop_price=cmd.stop_price,
            time_in_force=cmd.time_in_force.value if hasattr(cmd.time_in_force, "value") else (cmd.time_in_force or "GTC"),
            client_order_id=cmd.client_order_id,
        )

        resp = await self._adapter.place_order(req)
        return self._response_to_execution_order(resp, cmd)

    async def cancel_order(
        self, order_id: str, exchange_order_id: str
    ) -> ExecutionOrder:
        now = datetime.now(timezone.utc)
        await self._adapter.cancel_order(symbol="", exchange_order_id=exchange_order_id)
        return ExecutionOrder(
            order_id=order_id,
            exchange_order_id=exchange_order_id,
            exchange="",
            symbol="",
            side="",
            order_type="",
            quantity=Decimal("0"),
            price=None,
            stop_price=None,
            time_in_force=TimeInForce.GTC,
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
            created_at=now,
            updated_at=now,
            execution_latency_ms=0.0,
        )

    async def get_order_status(self, order_id: str) -> ExecutionOrder:
        resp = await self._adapter.get_order_status(symbol="", exchange_order_id=order_id)
        return self._response_to_execution_order(resp)

    async def get_balances(self) -> dict[str, AccountBalance]:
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

    # ── helpers ─────────────────────────────────────────────────

    def _response_to_execution_order(
        self,
        resp: Any,
        cmd: ExecutionCommand | None = None,
    ) -> ExecutionOrder:
        from crypto_trader.infrastructure.exchange.base import ExchangeOrderResponse

        now = datetime.now(timezone.utc)

        if isinstance(resp, ExchangeOrderResponse):
            filled = resp.filled_quantity
            remaining = resp.remaining_quantity
            return ExecutionOrder(
                order_id=str(ULID()),
                exchange_order_id=resp.exchange_order_id,
                exchange=cmd.exchange if cmd else "",
                symbol=resp.symbol,
                side=resp.side,
                order_type=resp.order_type,
                quantity=filled + remaining,
                price=resp.price,
                stop_price=resp.stop_price,
                time_in_force=TimeInForce.GTC,
                state=self._exchange_status_to_execution_state(resp.status),
                filled_quantity=filled,
                remaining_quantity=remaining,
                average_fill_price=resp.price,
                cumulative_commission=resp.commission,
                realized_pnl=Decimal("0"),
                unrealized_pnl=Decimal("0"),
                fills=(),
                client_order_id=cmd.client_order_id if cmd else None,
                strategy_id=cmd.strategy_id if cmd else None,
                parent_order_id=cmd.parent_command_id if cmd else None,
                child_order_ids=(),
                created_at=resp.received_at,
                updated_at=resp.received_at,
                execution_latency_ms=0.0,
            )

        # fallback: raw dict
        return ExecutionOrder(
            order_id=str(ULID()),
            exchange_order_id=str(resp.get("exchange_order_id", "")),
            exchange=str(resp.get("symbol", "")),
            symbol=str(resp.get("symbol", "")),
            side=str(resp.get("side", "")),
            order_type=str(resp.get("order_type", "")),
            quantity=Decimal(str(resp.get("quantity", 0))),
            price=Decimal(str(resp.get("price", 0))) if resp.get("price") is not None else None,
            stop_price=Decimal(str(resp.get("stop_price", 0))) if resp.get("stop_price") is not None else None,
            time_in_force=TimeInForce.GTC,
            state=self._exchange_status_to_execution_state(resp.get("status", "")),
            filled_quantity=Decimal(str(resp.get("filled_quantity", 0))),
            remaining_quantity=Decimal(str(resp.get("remaining_quantity", 0))),
            average_fill_price=Decimal(str(resp.get("price", 0))) if resp.get("price") else None,
            cumulative_commission=Decimal("0"),
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=str(resp.get("client_order_id", "")) or None,
            strategy_id=None,
            parent_order_id=None,
            child_order_ids=(),
            created_at=now,
            updated_at=now,
            execution_latency_ms=0.0,
        )

    @staticmethod
    def _exchange_status_to_execution_state(status: str) -> ExecutionState:
        mapping = {
            "NEW": ExecutionState.PENDING,
            "PARTIALLY_FILLED": ExecutionState.PARTIALLY_FILLED,
            "FILLED": ExecutionState.FILLED,
            "CANCELED": ExecutionState.CANCELLED,
            "CANCELLED": ExecutionState.CANCELLED,
            "REJECTED": ExecutionState.REJECTED,
            "EXPIRED": ExecutionState.EXPIRED,
        }
        return mapping.get(status.upper() if status else "", ExecutionState.PENDING)


# ────────────────────────────────────────────────────────────────
# LiveExecutionClient  ->  interface only
# ────────────────────────────────────────────────────────────────


class LiveExecutionClient(BaseExecutionClient):
    """Interface only — raises NotImplementedError for all methods."""

    @property
    def name(self) -> str:
        return "live"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.LIVE

    async def submit_order(self, cmd: ExecutionCommand) -> ExecutionOrder:
        raise NotImplementedError("Live execution not implemented")

    async def cancel_order(
        self, order_id: str, exchange_order_id: str
    ) -> ExecutionOrder:
        raise NotImplementedError("Live execution not implemented")

    async def get_order_status(self, order_id: str) -> ExecutionOrder:
        raise NotImplementedError("Live execution not implemented")

    async def get_balances(self) -> dict[str, AccountBalance]:
        raise NotImplementedError("Live execution not implemented")
