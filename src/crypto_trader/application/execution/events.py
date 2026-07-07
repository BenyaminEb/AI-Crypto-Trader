"""Execution event types.

Events emitted by the execution engine for external consumers
(logging, monitoring, webhooks).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from crypto_trader.application.execution.base import ExecutionState


# ── Event type constants ────────────────────────────────────────────

EVENT_EXECUTION_STARTED = "execution.started"
EVENT_EXECUTION_FINISHED = "execution.finished"
EVENT_ORDER_SUBMITTED = "order.submitted"
EVENT_ORDER_ACCEPTED = "order.accepted"
EVENT_ORDER_FILLED = "order.filled"
EVENT_ORDER_CANCELLED = "order.cancelled"
EVENT_ORDER_REJECTED = "order.rejected"
EVENT_POSITION_OPENED = "position.opened"
EVENT_POSITION_CLOSED = "position.closed"
EVENT_EXECUTION_FAILED = "execution.failed"
EVENT_EXECUTION_RECOVERED = "execution.recovered"


# ── Event dataclass ─────────────────────────────────────────────────


@dataclass(frozen=True)
class ExecutionEvent:
    """A typed event emitted by the execution engine."""

    event_id: str
    event_type: str
    order_id: str
    exchange: str
    symbol: str
    state: ExecutionState
    timestamp: datetime
    payload: dict[str, Any] = field(default_factory=dict)
