"""Tests for execution state machine."""
from __future__ import annotations

import pytest

from crypto_trader.application.execution.base import ExecutionState
from crypto_trader.application.execution.execution_state import (
    ExecutionStateMachine,
    IllegalStateTransition,
)


class TestIllegalStateTransition:
    def test_stores_current_and_attempted(self) -> None:
        exc = IllegalStateTransition(ExecutionState.PENDING, ExecutionState.FILLED)
        assert exc.current == ExecutionState.PENDING
        assert exc.attempted == ExecutionState.FILLED

    def test_message(self) -> None:
        exc = IllegalStateTransition(ExecutionState.PENDING, ExecutionState.FILLED)
        assert "PENDING" in str(exc)
        assert "FILLED" in str(exc)


class TestExecutionStateMachineValidTransitions:
    def test_pending_to_validated(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.PENDING, ExecutionState.VALIDATED
        )

    def test_validated_to_routed(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.VALIDATED, ExecutionState.ROUTED
        )

    def test_routed_to_acknowledged(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ROUTED, ExecutionState.ACKNOWLEDGED
        )

    def test_routed_to_rejected(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ROUTED, ExecutionState.REJECTED
        )

    def test_routed_to_failed(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ROUTED, ExecutionState.FAILED
        )

    def test_acknowledged_to_partially_filled(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ACKNOWLEDGED, ExecutionState.PARTIALLY_FILLED
        )

    def test_acknowledged_to_filled(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ACKNOWLEDGED, ExecutionState.FILLED
        )

    def test_acknowledged_to_cancelled(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ACKNOWLEDGED, ExecutionState.CANCELLED
        )

    def test_acknowledged_to_expired(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.ACKNOWLEDGED, ExecutionState.EXPIRED
        )

    def test_partially_filled_self_loop(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.PARTIALLY_FILLED, ExecutionState.PARTIALLY_FILLED
        )

    def test_partially_filled_to_filled(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.PARTIALLY_FILLED, ExecutionState.FILLED
        )

    def test_partially_filled_to_cancelled(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.PARTIALLY_FILLED, ExecutionState.CANCELLED
        )

    def test_partially_filled_to_expired(self) -> None:
        assert ExecutionStateMachine.validate_transition(
            ExecutionState.PARTIALLY_FILLED, ExecutionState.EXPIRED
        )


class TestExecutionStateMachineInvalidTransitions:
    @pytest.mark.parametrize(
        "current,attempted",
        [
            (ExecutionState.PENDING, ExecutionState.FILLED),
            (ExecutionState.PENDING, ExecutionState.ROUTED),
            (ExecutionState.VALIDATED, ExecutionState.FILLED),
            (ExecutionState.ROUTED, ExecutionState.CANCELLED),
            (ExecutionState.ACKNOWLEDGED, ExecutionState.ROUTED),
            (ExecutionState.FILLED, ExecutionState.PENDING),
            (ExecutionState.CANCELLED, ExecutionState.PENDING),
            (ExecutionState.REJECTED, ExecutionState.ACKNOWLEDGED),
            (ExecutionState.FAILED, ExecutionState.ROUTED),
        ],
    )
    def test_invalid_transitions(
        self, current: ExecutionState, attempted: ExecutionState
    ) -> None:
        assert not ExecutionStateMachine.validate_transition(current, attempted)

    def test_assert_transition_raises(self) -> None:
        with pytest.raises(IllegalStateTransition) as excinfo:
            ExecutionStateMachine.assert_transition(
                ExecutionState.PENDING, ExecutionState.FILLED
            )
        assert excinfo.value.current == ExecutionState.PENDING
        assert excinfo.value.attempted == ExecutionState.FILLED


class TestTerminalStates:
    @pytest.mark.parametrize(
        "state",
        [
            ExecutionState.FILLED,
            ExecutionState.CANCELLED,
            ExecutionState.EXPIRED,
            ExecutionState.REJECTED,
            ExecutionState.FAILED,
        ],
    )
    def test_terminal_states(self, state: ExecutionState) -> None:
        assert ExecutionStateMachine.is_terminal(state)

    @pytest.mark.parametrize(
        "state",
        [
            ExecutionState.PENDING,
            ExecutionState.VALIDATED,
            ExecutionState.ROUTED,
            ExecutionState.ACKNOWLEDGED,
            ExecutionState.PARTIALLY_FILLED,
        ],
    )
    def test_non_terminal_states(self, state: ExecutionState) -> None:
        assert not ExecutionStateMachine.is_terminal(state)

    def test_terminal_states_empty_transitions(self) -> None:
        for state in (
            ExecutionState.FILLED,
            ExecutionState.CANCELLED,
            ExecutionState.EXPIRED,
            ExecutionState.REJECTED,
            ExecutionState.FAILED,
        ):
            assert ExecutionStateMachine.TRANSITIONS[state] == set()
