"""MEXC execution client adapter."""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.execution.base import ExecutionMode


class MexcExecutionClient(ExchangeExecutionClient):
    """Exchange execution client for MEXC."""

    @property
    def name(self) -> str:
        return "mexc"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX
