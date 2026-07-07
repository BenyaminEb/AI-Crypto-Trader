"""Session manager — create, start, stop, and query execution sessions.

Manages the lifecycle of multiple ExecutionSessions within a node.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from ulid import ULID

from crypto_trader.application.execution.execution_session import (
    ExecutionSession,
)
from crypto_trader.application.node.base import EnvironmentMode

logger = logging.getLogger("crypto_trader.node.session")


class SessionManager:
    """Manages execution sessions across exchanges and modes."""

    def __init__(self) -> None:
        self._sessions: dict[str, ExecutionSession] = {}

    async def create_session(
        self, exchange: str, mode: EnvironmentMode
    ) -> str:
        """Create a new session and return its ID."""
        session = ExecutionSession(
            session_id=str(ULID()),
            exchange=exchange,
            mode=mode.value,
        )
        self._sessions[session.session_id] = session
        logger.debug(
            "Created session %s for %s/%s",
            session.session_id, exchange, mode.value,
        )
        return session.session_id

    async def start_session(self, session_id: str) -> None:
        """Start a session by ID."""
        session = self._sessions.get(session_id)
        if session is None:
            raise ValueError(f"Session not found: {session_id}")
        session.start()
        logger.info("Session %s started", session_id)

    async def stop_session(self, session_id: str) -> None:
        """Stop a session by ID."""
        session = self._sessions.get(session_id)
        if session is None:
            raise ValueError(f"Session not found: {session_id}")
        session.stop()
        logger.info(
            "Session %s stopped (duration=%.1fs)",
            session_id, session.duration_seconds,
        )

    def get_session(self, session_id: str) -> ExecutionSession | None:
        """Get a session by ID."""
        return self._sessions.get(session_id)

    def list_sessions(self) -> list[ExecutionSession]:
        """List all sessions."""
        return list(self._sessions.values())

    def count(self) -> int:
        """Number of tracked sessions."""
        return len(self._sessions)
