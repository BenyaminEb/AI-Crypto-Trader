"""Tests for DeadLetterQueue and RecoveryQueue."""
from __future__ import annotations

import pytest

from crypto_trader.application.operations.queues import (
    DeadLetterMessage,
    DeadLetterQueue,
    RecoveryQueue,
)


class TestDeadLetterMessage:
    def test_frozen_dataclass(self) -> None:
        msg = DeadLetterMessage(
            message_id="m1",
            source="execution_engine",
            payload={"order_id": "ord-1"},
            error="Timeout",
        )
        assert msg.message_id == "m1"
        assert msg.source == "execution_engine"
        assert msg.error == "Timeout"

    def test_immutability(self) -> None:
        msg = DeadLetterMessage(
            message_id="m1", source="s", payload={}, error="e"
        )
        with pytest.raises(AttributeError):
            msg.error = "new"  # type: ignore[misc]


class TestDeadLetterQueue:
    def test_put_and_get(self) -> None:
        dlq = DeadLetterQueue(max_size=10)
        dlq.put("engine", {"id": 1}, "fail")
        msg = dlq.get()
        assert msg is not None
        assert msg.source == "engine"
        assert msg.error == "fail"

    def test_get_empty_returns_none(self) -> None:
        dlq = DeadLetterQueue()
        assert dlq.get() is None

    def test_max_size_drops_oldest(self) -> None:
        dlq = DeadLetterQueue(max_size=2)
        dlq.put("a", {}, "e1")
        dlq.put("b", {}, "e2")
        dlq.put("c", {}, "e3")  # should drop "a"
        assert dlq.size() == 2
        first = dlq.get()
        assert first is not None
        assert first.source == "b"

    def test_get_all_returns_all(self) -> None:
        dlq = DeadLetterQueue(max_size=10)
        dlq.put("a", {}, "e1")
        dlq.put("b", {}, "e2")
        all_msgs = dlq.get_all()
        assert len(all_msgs) == 2
        # Queue still has them
        assert dlq.size() == 2

    def test_clear(self) -> None:
        dlq = DeadLetterQueue(max_size=10)
        dlq.put("a", {}, "e1")
        dlq.clear()
        assert dlq.size() == 0
        assert dlq.get() is None

    def test_size(self) -> None:
        dlq = DeadLetterQueue(max_size=10)
        assert dlq.size() == 0
        dlq.put("a", {}, "e1")
        assert dlq.size() == 1


class TestRecoveryQueue:
    def test_enqueue_dequeue(self) -> None:
        rq = RecoveryQueue()
        rq.enqueue("task1")
        rq.enqueue("task2")
        assert rq.dequeue() == "task1"
        assert rq.dequeue() == "task2"

    def test_dequeue_empty_returns_none(self) -> None:
        rq = RecoveryQueue()
        assert rq.dequeue() is None

    def test_size(self) -> None:
        rq = RecoveryQueue()
        assert rq.size() == 0
        rq.enqueue("task")
        assert rq.size() == 1
