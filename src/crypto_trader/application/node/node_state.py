"""Node state machine — validates transitions between NodeState values.

Enforces legal lifecycle transitions for the trading node.
"""

from __future__ import annotations

from crypto_trader.application.node.base import NodeState


class IllegalNodeTransition(Exception):
    """Raised when an illegal node state transition is attempted."""

    def __init__(self, current: NodeState, attempted: NodeState) -> None:
        self.current = current
        self.attempted = attempted
        super().__init__(
            f"Illegal node transition: {current.value} -> {attempted.value}"
        )


class NodeStateMachine:
    """Validates and enforces node state transitions.

    Legal transitions:

        STOPPED   -> STARTING
        STARTING  -> RUNNING | ERROR
        RUNNING   -> STOPPING | ERROR | RECOVERING
        RECOVERING -> RUNNING | ERROR | STOPPING
        STOPPING  -> STOPPED | ERROR
        ERROR     -> STARTING | STOPPED | RECOVERING
    """

    TRANSITIONS: dict[NodeState, set[NodeState]] = {
        NodeState.STOPPED: {NodeState.STARTING},
        NodeState.STARTING: {NodeState.RUNNING, NodeState.ERROR},
        NodeState.RUNNING: {
            NodeState.STOPPING,
            NodeState.ERROR,
            NodeState.RECOVERING,
        },
        NodeState.RECOVERING: {
            NodeState.RUNNING,
            NodeState.ERROR,
            NodeState.STOPPING,
        },
        NodeState.STOPPING: {NodeState.STOPPED, NodeState.ERROR},
        NodeState.ERROR: {
            NodeState.STARTING,
            NodeState.STOPPED,
            NodeState.RECOVERING,
        },
    }

    @staticmethod
    def validate_transition(
        current: NodeState, next_state: NodeState
    ) -> bool:
        """Return True if the transition is allowed."""
        allowed = NodeStateMachine.TRANSITIONS.get(current, set())
        return next_state in allowed

    @staticmethod
    def assert_transition(
        current: NodeState, next_state: NodeState
    ) -> None:
        """Validate or raise IllegalNodeTransition."""
        if not NodeStateMachine.validate_transition(current, next_state):
            raise IllegalNodeTransition(current, next_state)

    @staticmethod
    def is_terminal(state: NodeState) -> bool:
        """Return True if state is terminal (no outbound transitions)."""
        return state == NodeState.STOPPED
