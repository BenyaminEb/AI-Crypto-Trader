"""Execution journal and audit log for operational transparency."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from ulid import ULID


class ExecutionJournal:
    """Immutable journal of execution events.

    Records every order submission, cancellation, fill, and rejection
    for later analysis and debugging.
    """

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    def record(self, entry: dict[str, Any]) -> None:
        """Record a journal entry with auto-generated timestamp."""
        record = {
            "journal_id": str(ULID()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **entry,
        }
        self._entries.append(record)

    def get_entries(self, limit: int = 100) -> list[dict[str, Any]]:
        """Get the most recent entries."""
        return list(self._entries[-limit:])

    def get_entries_by_order(self, order_id: str) -> list[dict[str, Any]]:
        """Get all journal entries for a specific order."""
        return [
            e for e in self._entries if e.get("order_id") == order_id
        ]


class AuditLog:
    """Immutable audit trail for administrative actions.

    Tracks who did what to which resource and when.
    """

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    def log(
        self,
        action: str,
        actor: str,
        resource: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Record an audit log entry."""
        entry: dict[str, Any] = {
            "audit_id": str(ULID()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "actor": actor,
            "resource": resource,
            "details": details or {},
        }
        self._entries.append(entry)

    def query(
        self,
        action: str | None = None,
        actor: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Query audit log with optional filters."""
        results = self._entries
        if action:
            results = [e for e in results if e.get("action") == action]
        if actor:
            results = [e for e in results if e.get("actor") == actor]
        return list(results[-limit:])
