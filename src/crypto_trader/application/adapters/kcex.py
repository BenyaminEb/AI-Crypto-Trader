"""KCEX execution client adapter."""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.execution.base import ExecutionMode


class KcexExecutionClient(ExchangeExecutionClient):
    """Exchange execution client for KCEX."""

    @property
    def name(self) -> str:
        return "kcex"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX
