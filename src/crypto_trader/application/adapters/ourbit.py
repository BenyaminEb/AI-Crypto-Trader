"""Ourbit execution client adapter."""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.execution.base import ExecutionMode


class OurbitExecutionClient(ExchangeExecutionClient):
    """Exchange execution client for Ourbit."""

    @property
    def name(self) -> str:
        return "ourbit"

    @property
    def mode(self) -> ExecutionMode:
        return ExecutionMode.SANDBOX
