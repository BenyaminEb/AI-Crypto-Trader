"""Execution session — tracks a single trading session's context and lifecycle.

Each session represents a continuous period of execution for a given
exchange and mode. Sessions are created, started, and stopped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from ulid import ULID

from crypto_trader.application.execution.base import (
    AccountState,
    ExecutionMode,
)


@dataclass
class ExecutionContext:
    """Runtime context for an execution session.

    Mutable — updated as orders, fills, and settlements occur.
    """

    exchange: str
    mode: ExecutionMode
    account: AccountState = field(
        default_factory=lambda: AccountState(exchange="")
    )
    started_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    total_orders: int = 0
    total_fills: int = 0
    total_commission: Decimal = Decimal("0")
    total_volume: Decimal = Decimal("0")


class ExecutionSession:
    """A single execution session with start/stop lifecycle."""

    def __init__(
        self,
        session_id: str,
        exchange: str,
        mode: ExecutionMode,
    ) -> None:
        self._session_id = session_id
        self._exchange = exchange
        self._mode = mode
        self._context = ExecutionContext(
            exchange=exchange,
            mode=mode,
        )
        self._started_at: datetime | None = None
        self._stopped_at: datetime | None = None
        self._running = False

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def mode(self) -> ExecutionMode:
        return self._mode

    @property
    def context(self) -> ExecutionContext:
        return self._context

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def duration_seconds(self) -> float:
        """Elapsed seconds since start. Returns 0 if not started."""
        if self._started_at is None:
            return 0.0
        end = self._stopped_at or datetime.now(timezone.utc)
        return (end - self._started_at).total_seconds()

    def start(self) -> None:
        """Begin the session."""
        if self._running:
            raise RuntimeError(f"Session already running: {self._session_id}")
        self._running = True
        self._started_at = datetime.now(timezone.utc)
        self._stopped_at = None
        self._context.started_at = self._started_at

    def stop(self) -> None:
        """End the session."""
        if not self._running:
            raise RuntimeError(f"Session not running: {self._session_id}")
        self._running = False
        self._stopped_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        """Serialize session state for monitoring."""
        return {
            "session_id": self._session_id,
            "exchange": self._exchange,
            "mode": self._mode.value,
            "is_running": self._running,
            "duration_seconds": self.duration_seconds,
            "started_at": self._started_at.isoformat() if self._started_at else None,
            "stopped_at": self._stopped_at.isoformat() if self._stopped_at else None,
            "total_orders": self._context.total_orders,
            "total_fills": self._context.total_fills,
            "total_commission": str(self._context.total_commission),
            "total_volume": str(self._context.total_volume),
        }
