"""LBank execution client adapter."""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.execution.base import ExecutionMode


class LbankExecutionClient(ExchangeExecutionClient):
    """Exchange execution client for LBank."""

    @property
    def name(self) -> str:
        return "lbank"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX
