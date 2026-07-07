"""Toobit execution client adapter."""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.execution.base import ExecutionMode


class ToobitExecutionClient(ExchangeExecutionClient):
    """Exchange execution client for Toobit."""

    @property
    def name(self) -> str:
        return "toobit"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX
