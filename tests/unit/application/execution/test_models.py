"""Tests for execution models re-exports."""
from __future__ import annotations

from crypto_trader.application.execution.models import (
    AccountBalance,
    AccountState,
    ExecutionCommand,
    ExecutionFill,
    ExecutionOrder,
    PositionRecord,
)
from crypto_trader.application.execution.base import (
    AccountBalance as BaseAccountBalance,
    AccountState as BaseAccountState,
    ExecutionCommand as BaseExecutionCommand,
    ExecutionFill as BaseExecutionFill,
    ExecutionOrder as BaseExecutionOrder,
    PositionRecord as BasePositionRecord,
)


class TestModelsReExports:
    def test_account_balance(self) -> None:
        assert AccountBalance is BaseAccountBalance

    def test_account_state(self) -> None:
        assert AccountState is BaseAccountState

    def test_execution_command(self) -> None:
        assert ExecutionCommand is BaseExecutionCommand

    def test_execution_fill(self) -> None:
        assert ExecutionFill is BaseExecutionFill

    def test_execution_order(self) -> None:
        assert ExecutionOrder is BaseExecutionOrder

    def test_position_record(self) -> None:
        assert PositionRecord is BasePositionRecord
