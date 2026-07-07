"""Tests for execution events."""
from __future__ import annotations

from datetime import datetime, timezone

from crypto_trader.application.execution.base import ExecutionState
from crypto_trader.application.execution.events import (
    EVENT_EXECUTION_FAILED,
    EVENT_EXECUTION_FINISHED,
    EVENT_EXECUTION_RECOVERED,
    EVENT_EXECUTION_STARTED,
    EVENT_ORDER_ACCEPTED,
    EVENT_ORDER_CANCELLED,
    EVENT_ORDER_FILLED,
    EVENT_ORDER_REJECTED,
    EVENT_ORDER_SUBMITTED,
    EVENT_POSITION_CLOSED,
    EVENT_POSITION_OPENED,
    ExecutionEvent,
)


class TestEventConstants:
    def test_all_constants_defined(self) -> None:
        assert EVENT_EXECUTION_STARTED == "execution.started"
        assert EVENT_EXECUTION_FINISHED == "execution.finished"
        assert EVENT_ORDER_SUBMITTED == "order.submitted"
        assert EVENT_ORDER_ACCEPTED == "order.accepted"
        assert EVENT_ORDER_FILLED == "order.filled"
        assert EVENT_ORDER_CANCELLED == "order.cancelled"
        assert EVENT_ORDER_REJECTED == "order.rejected"
        assert EVENT_POSITION_OPENED == "position.opened"
        assert EVENT_POSITION_CLOSED == "position.closed"
        assert EVENT_EXECUTION_FAILED == "execution.failed"
        assert EVENT_EXECUTION_RECOVERED == "execution.recovered"


class TestExecutionEvent:
    def test_event_creation(self) -> None:
        event = ExecutionEvent(
            event_id="evt-1",
            event_type=EVENT_ORDER_SUBMITTED,
            order_id="ord-1",
            exchange="binance",
            symbol="BTC/USDT",
            state=ExecutionState.PENDING,
            timestamp=datetime.now(timezone.utc),
        )
        assert event.event_id == "evt-1"
        assert event.event_type == "order.submitted"
        assert event.order_id == "ord-1"
        assert event.state == ExecutionState.PENDING

    def test_event_with_payload(self) -> None:
        event = ExecutionEvent(
            event_id="evt-2",
            event_type=EVENT_ORDER_FILLED,
            order_id="ord-1",
            exchange="binance",
            symbol="BTC/USDT",
            state=ExecutionState.FILLED,
            timestamp=datetime.now(timezone.utc),
            payload={"filled_quantity": "0.1", "price": "50000"},
        )
        assert event.payload["filled_quantity"] == "0.1"

    def test_event_default_payload(self) -> None:
        event = ExecutionEvent(
            event_id="evt-3",
            event_type=EVENT_EXECUTION_STARTED,
            order_id="",
            exchange="binance",
            symbol="",
            state=ExecutionState.PENDING,
            timestamp=datetime.now(timezone.utc),
        )
        assert event.payload == {}
