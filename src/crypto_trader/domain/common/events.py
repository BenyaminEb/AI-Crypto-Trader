"""Shared/global domain events.

Events that span multiple bounded contexts or are fired at the
application level (e.g., system health, error events).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from ulid import ULID


@dataclass(frozen=True)
class IntegrationEvent:
    """Base for events that cross bounded context boundaries."""

    event_id: str = field(default_factory=lambda: str(ULID()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: str = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "event_type", self.__class__.__name__)


class SystemEvent(IntegrationEvent):
    """System-level events (health, lifecycle, errors)."""
    ...


@dataclass(frozen=True)
class ErrorOccurred(SystemEvent):
    """Emitted when a critical domain error occurs."""

    error_code: str = ""
    message: str = ""
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SystemHealthReported(SystemEvent):
    """Periodic system health status."""

    service: str = ""
    status: str = "healthy"
    metrics: dict[str, Any] = field(default_factory=dict)
