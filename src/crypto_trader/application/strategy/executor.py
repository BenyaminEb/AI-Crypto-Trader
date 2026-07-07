"""StrategyExecutor — runs a strategy and validates its signal.

Coordinates: context → strategy evaluation → validation.
"""
from __future__ import annotations

from typing import Any

from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
)
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.validator import (
    StrategyValidator,
)


class StrategyExecutor:
    """Executes a strategy and validates its output.

    Pure orchestration — no I/O.
    """

    def __init__(
        self,
        strategy: BaseStrategy,
        validator: StrategyValidator | None = None,
    ) -> None:
        self._strategy = strategy
        self._validator = validator or StrategyValidator()

    @property
    def strategy(self) -> BaseStrategy:
        return self._strategy

    async def execute(self, ctx: StrategyContext) -> Signal:
        """Run strategy and validate signal."""
        signal = await self._strategy.evaluate(ctx)
        return self._validator.validate_signal(signal)
