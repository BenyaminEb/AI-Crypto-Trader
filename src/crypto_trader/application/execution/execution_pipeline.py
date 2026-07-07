"""Execution pipeline — Signal -> RiskEngine -> ExecutionEngine.

Defines the processing pipeline that takes a strategy Signal
through risk validation to final execution.
"""

from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.execution.base import (
    ExecutionMode,
    ExecutionOrder,
)
from crypto_trader.application.strategy.base import Signal

logger = logging.getLogger("crypto_trader.execution.pipeline")


class ExecutionPipeline:
    """Chains signal processing through risk then execution.

    Flow:
      1. Signal received
      2. RiskEngine validates (checks limits, drawdown, exposure)
      3. If approved, ExecutionEngine executes
      4. ExecutionOrder returned
    """

    def __init__(
        self,
        risk_engine: Any,
        execution_engine: Any,
    ) -> None:
        self._risk = risk_engine
        self._execution = execution_engine

    async def process(
        self,
        signal: Signal,
        mode: ExecutionMode = ExecutionMode.PAPER,
    ) -> ExecutionOrder:
        """Process signal through risk -> execution pipeline.

        Args:
            signal: Strategy signal to process.
            mode: Execution mode (default PAPER).

        Returns:
            ExecutionOrder from the execution engine.

        Raises:
            ValueError: If risk engine rejects the signal.
        """
        logger.debug(
            "Pipeline processing signal: %s %s",
            signal.strategy, signal.decision.value,
        )

        # 1. Risk validation
        approved = await self._risk.validate_signal(signal)
        if not approved:
            reason = getattr(
                self._risk, "last_rejection_reason", "Risk check failed"
            )
            logger.warning(
                "Signal rejected by risk: %s - %s",
                signal.strategy, reason,
            )
            raise ValueError(f"Risk rejection: {reason}")

        # 2. Risk-adjusted signal (some engines return adjusted params)
        adjusted_signal = signal
        if hasattr(self._risk, "adjust_signal"):
            adjusted = await self._risk.adjust_signal(signal)
            if adjusted is not None:
                adjusted_signal = adjusted

        # 3. Execute
        execution_order = await self._execution.execute_signal(
            adjusted_signal, mode=mode
        )

        logger.debug(
            "Pipeline completed: signal %s -> order %s",
            signal.strategy, execution_order.order_id,
        )

        return execution_order
