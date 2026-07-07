"""Dead letter queue and recovery queue for failed messages."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from ulid import ULID


@dataclass(frozen=True)
class DeadLetterMessage:
    """A message that could not be processed."""

    message_id: str
    source: str
    payload: Any
    error: str
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class DeadLetterQueue:
    """Queue for messages that failed processing.

    Args:
        max_size: Max messages to retain. Oldest dropped on overflow.
    """

    def __init__(self, max_size: int = 1000) -> None:
        self._max_size = max_size
        self._messages: deque[DeadLetterMessage] = deque(maxlen=max_size)

    def put(self, source: str, payload: Any, error: str) -> None:
        """Add a failed message to the dead letter queue."""
        msg = DeadLetterMessage(
            message_id=str(ULID()),
            source=source,
            payload=payload,
            error=error,
        )
        self._messages.append(msg)

    def get(self) -> DeadLetterMessage | None:
        """Retrieve the oldest message (FIFO)."""
        if not self._messages:
            return None
        return self._messages.popleft()

    def get_all(self) -> list[DeadLetterMessage]:
        """Get all messages without removing them."""
        return list(self._messages)

    def size(self) -> int:
        """Current queue size."""
        return len(self._messages)

    def clear(self) -> None:
        """Remove all messages."""
        self._messages.clear()


class RecoveryQueue:
    """Simple FIFO queue for tasks awaiting recovery."""

    def __init__(self) -> None:
        self._tasks: deque[Any] = deque()

    def enqueue(self, task: Any) -> None:
        """Add a task to the recovery queue."""
        self._tasks.append(task)

    def dequeue(self) -> Any | None:
        """Retrieve the oldest task."""
        if not self._tasks:
            return None
        return self._tasks.popleft()

    def size(self) -> int:
        """Current queue size."""
        return len(self._tasks)
