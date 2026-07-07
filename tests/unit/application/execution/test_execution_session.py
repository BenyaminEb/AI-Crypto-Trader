"""Tests for ExecutionSession."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from crypto_trader.application.execution.base import ExecutionMode
from crypto_trader.application.execution.execution_session import (
    ExecutionContext,
    ExecutionSession,
)


class TestExecutionSession:
    def test_session_creation_with_id(self) -> None:
        session = ExecutionSession(
            session_id="sess-1",
            exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        assert session.session_id == "sess-1"
        assert session.exchange == "binance"
        assert session.mode == ExecutionMode.PAPER
        assert not session.is_running
        assert session.duration_seconds == 0.0

    def test_start_sets_running(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        session.start()
        assert session.is_running
        assert session.duration_seconds >= 0.0

    def test_stop_ends_session(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        session.start()
        session.stop()
        assert not session.is_running
        assert session.duration_seconds > 0.0

    def test_start_twice_raises(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        session.start()
        with pytest.raises(RuntimeError, match="already running"):
            session.start()

    def test_stop_not_running_raises(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        with pytest.raises(RuntimeError, match="not running"):
            session.stop()

    def test_to_dict(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        d = session.to_dict()
        assert d["session_id"] == "sess-1"
        assert d["exchange"] == "binance"
        assert d["mode"] == "paper"
        assert d["is_running"] is False
        assert d["started_at"] is None
        assert d["stopped_at"] is None

    def test_to_dict_after_start_stop(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        session.start()
        session.stop()
        d = session.to_dict()
        assert d["started_at"] is not None
        assert d["stopped_at"] is not None
        assert d["duration_seconds"] > 0.0

    def test_context_property(self) -> None:
        session = ExecutionSession(
            session_id="sess-1", exchange="binance",
            mode=ExecutionMode.PAPER,
        )
        ctx = session.context
        assert isinstance(ctx, ExecutionContext)
        assert ctx.exchange == "binance"


class TestExecutionContext:
    def test_defaults(self) -> None:
        ctx = ExecutionContext(exchange="binance", mode=ExecutionMode.PAPER)
        assert ctx.exchange == "binance"
        assert ctx.mode == ExecutionMode.PAPER
        assert ctx.total_orders == 0
        assert ctx.total_fills == 0
        assert isinstance(ctx.started_at, datetime)
