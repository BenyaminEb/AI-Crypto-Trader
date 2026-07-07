"""Tests for NodeStateMachine."""
from __future__ import annotations

import pytest

from crypto_trader.application.node.base import NodeState
from crypto_trader.application.node.node_state import (
    IllegalNodeTransition,
    NodeStateMachine,
)


class TestIllegalNodeTransition:
    def test_stores_current_and_attempted(self) -> None:
        exc = IllegalNodeTransition(NodeState.STOPPED, NodeState.RUNNING)
        assert exc.current == NodeState.STOPPED
        assert exc.attempted == NodeState.RUNNING

    def test_message(self) -> None:
        exc = IllegalNodeTransition(NodeState.STOPPED, NodeState.RUNNING)
        assert "stopped" in str(exc)
        assert "running" in str(exc)


class TestNodeStateMachineValidTransitions:
    @pytest.mark.parametrize(
        "current,next_state",
        [
            (NodeState.STOPPED, NodeState.STARTING),
            (NodeState.STARTING, NodeState.RUNNING),
            (NodeState.RUNNING, NodeState.STOPPING),
            (NodeState.STOPPING, NodeState.STOPPED),
            (NodeState.RUNNING, NodeState.ERROR),
            (NodeState.ERROR, NodeState.RECOVERING),
            (NodeState.RECOVERING, NodeState.RUNNING),
            (NodeState.RECOVERING, NodeState.STOPPING),
            (NodeState.STARTING, NodeState.ERROR),
            (NodeState.ERROR, NodeState.STARTING),
            (NodeState.ERROR, NodeState.STOPPED),
            (NodeState.RUNNING, NodeState.RECOVERING),
            (NodeState.RECOVERING, NodeState.ERROR),
            (NodeState.RECOVERING, NodeState.STOPPING),
            (NodeState.STOPPING, NodeState.ERROR),
        ],
    )
    def test_valid_transitions(
        self, current: NodeState, next_state: NodeState
    ) -> None:
        assert NodeStateMachine.validate_transition(current, next_state)

    def test_assert_transition_valid(self) -> None:
        NodeStateMachine.assert_transition(
            NodeState.STOPPED, NodeState.STARTING
        )


class TestNodeStateMachineInvalidTransitions:
    @pytest.mark.parametrize(
        "current,next_state",
        [
            (NodeState.STOPPED, NodeState.RUNNING),
            (NodeState.STARTING, NodeState.STOPPED),
            (NodeState.ERROR, NodeState.RUNNING),
            (NodeState.STOPPED, NodeState.ERROR),
            (NodeState.RUNNING, NodeState.STARTING),
            (NodeState.STOPPING, NodeState.RUNNING),
        ],
    )
    def test_invalid_transitions(
        self, current: NodeState, next_state: NodeState
    ) -> None:
        assert not NodeStateMachine.validate_transition(current, next_state)

    def test_assert_transition_raises(self) -> None:
        with pytest.raises(IllegalNodeTransition) as excinfo:
            NodeStateMachine.assert_transition(
                NodeState.STOPPED, NodeState.RUNNING
            )
        assert excinfo.value.current == NodeState.STOPPED
        assert excinfo.value.attempted == NodeState.RUNNING


class TestTerminalDetection:
    def test_stopped_is_terminal(self) -> None:
        assert NodeStateMachine.is_terminal(NodeState.STOPPED)

    def test_other_states_not_terminal(self) -> None:
        for state in (
            NodeState.STARTING,
            NodeState.RUNNING,
            NodeState.STOPPING,
            NodeState.ERROR,
            NodeState.RECOVERING,
        ):
            assert not NodeStateMachine.is_terminal(state)
