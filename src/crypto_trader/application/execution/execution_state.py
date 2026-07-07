"""State machine for order lifecycle.

Defines legal transitions between ExecutionState values
and raises on illegal moves.
"""
from __future__ import annotations

from crypto_trader.application.execution.base import ExecutionState

# ── Terminal states ─────────────────────────────────────────────────

_TERMINAL_STATES: frozenset[ExecutionState] = frozenset({
    ExecutionState.FILLED,
    ExecutionState.CANCELLED,
    ExecutionState.EXPIRED,
    ExecutionState.REJECTED,
    ExecutionState.FAILED,
})


class IllegalStateTransition(Exception):
    """Raised when an order attempts an illegal state transition."""

    def __init__(self, current: ExecutionState, attempted: ExecutionState) -> None:
        self.current = current
        self.attempted = attempted
        super().__init__(f"Illegal transition: {current.value} → {attempted.value}")


class ExecutionStateMachine:
    """Validates and enforces order state transitions.

    Legal transitions:

        PENDING → VALIDATED
        VALIDATED → ROUTED
        ROUTED → ACKNOWLEDGED | REJECTED | FAILED
        ACKNOWLEDGED → PARTIALLY_FILLED | FILLED | CANCELLED | EXPIRED
        PARTIALLY_FILLED → PARTIALLY_FILLED | FILLED | CANCELLED | EXPIRED

    Terminal: FILLED, CANCELLED, EXPIRED, REJECTED, FAILED (no outbound).
    """

    TRANSITIONS: dict[ExecutionState, set[ExecutionState]] = {
        ExecutionState.PENDING: {ExecutionState.VALIDATED},
        ExecutionState.VALIDATED: {ExecutionState.ROUTED},
        ExecutionState.ROUTED: {
            ExecutionState.ACKNOWLEDGED,
            ExecutionState.REJECTED,
            ExecutionState.FAILED,
        },
        ExecutionState.ACKNOWLEDGED: {
            ExecutionState.PARTIALLY_FILLED,
            ExecutionState.FILLED,
            ExecutionState.CANCELLED,
            ExecutionState.EXPIRED,
        },
        ExecutionState.PARTIALLY_FILLED: {
            ExecutionState.PARTIALLY_FILLED,
            ExecutionState.FILLED,
            ExecutionState.CANCELLED,
            ExecutionState.EXPIRED,
        },
        # Terminal — no transitions out
        ExecutionState.FILLED: set(),
        ExecutionState.CANCELLED: set(),
        ExecutionState.EXPIRED: set(),
        ExecutionState.REJECTED: set(),
        ExecutionState.FAILED: set(),
    }

    @staticmethod
    def validate_transition(
        current: ExecutionState,
        next_state: ExecutionState,
    ) -> bool:
        """Return True if the transition is allowed."""
        allowed = ExecutionStateMachine.TRANSITIONS.get(current, set())
        return next_state in allowed

    @staticmethod
    def assert_transition(
        current: ExecutionState,
        next_state: ExecutionState,
    ) -> None:
        """Validate or raise IllegalStateTransition."""
        if not ExecutionStateMachine.validate_transition(current, next_state):
            raise IllegalStateTransition(current, next_state)

    @staticmethod
    def is_terminal(state: ExecutionState) -> bool:
        """Return True if the state is terminal (no further transitions)."""
        return state in _TERMINAL_STATES
