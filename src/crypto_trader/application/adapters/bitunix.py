"""Bitunix execution client adapter."""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.execution.base import ExecutionMode


class BitunixExecutionClient(ExchangeExecutionClient):
    """Exchange execution client for Bitunix."""

    @property
    def name(self) -> str:
        return "bitunix"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX
