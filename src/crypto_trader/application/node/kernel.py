"""TradingKernel — the main orchestration loop.

Coordinates the full signal pipeline:
  MarketData -> Indicators -> Strategy -> Risk -> Execution -> Portfolio
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from ulid import ULID

from crypto_trader.application.node.base import (
    NodeConfiguration,
    NodeContext,
    NodeState,
)
from crypto_trader.application.strategy.base import Signal

logger = logging.getLogger("crypto_trader.node.kernel")


class TradingKernel:
    """Main trading loop.

    Processes market data through the strategy pipeline for each
    configured symbol and timeframe. Runs asynchronously.
    """

    def __init__(
        self,
        config: NodeConfiguration,
        indicator_engine: Any,
        strategy_engine: Any,
        risk_engine: Any,
        execution_engine: Any,
        portfolio_engine: Any,
        market_data: Any,
    ) -> None:
        self._config = config
        self._indicators = indicator_engine
        self._strategies = strategy_engine
        self._risk = risk_engine
        self._execution = execution_engine
        self._portfolio = portfolio_engine
        self._market_data = market_data

        self._running = False
        self._task: asyncio.Task[Any] | None = None
        self._context: NodeContext | None = None

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def context(self) -> NodeContext | None:
        return self._context

    async def run(self) -> None:
        """Main trading loop.

        For each configured (symbol, timeframe) pair:
          1. Fetch market data
          2. Compute indicators
          3. Run strategies -> Signal
          4. Validate via RiskEngine
          5. Execute via ExecutionEngine
          6. Portfolio snapshot
        """
        self._running = True
        logger.info(
            "Kernel started: %d symbols, %d timeframes, %d strategies",
            len(self._config.symbols),
            len(self._config.timeframes),
            len(self._config.strategies),
        )

        try:
            while self._running:
                for symbol in self._config.symbols:
                    for timeframe in self._config.timeframes:
                        try:
                            await self._process_symbol_timeframe(
                                symbol, timeframe
                            )
                        except asyncio.CancelledError:
                            raise
                        except Exception:
                            logger.exception(
                                "Error processing %s %s",
                                symbol, timeframe,
                            )
                            if self._context:
                                self._context.total_errors += 1

                # Brief sleep between full cycles
                await asyncio.sleep(1.0)

        except asyncio.CancelledError:
            logger.info("Kernel cancelled")
        finally:
            self._running = False
            logger.info("Kernel stopped")

    async def stop(self) -> None:
        """Stop the trading loop."""
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _process_symbol_timeframe(
        self, symbol: str, timeframe: str
    ) -> None:
        """Process one (symbol, timeframe) tick.

        Full pipeline:
        MarketData -> Indicators -> Strategy -> Risk -> Execution -> Portfolio
        """
        exchange = self._config.exchange

        # 1. Fetch market data
        try:
            data = await self._market_data.get_data(
                exchange, symbol, timeframe
            )
        except Exception:
            logger.debug("No data for %s %s — skipping", symbol, timeframe)
            return

        if data is None:
            return

        # 2. Compute indicators
        indicators = await self._indicators.compute(
            exchange, symbol, timeframe, data
        )

        # 3. Run strategies
        for strategy_name in self._config.strategies:
            signal = await self._strategies.evaluate(
                strategy_name=strategy_name,
                exchange=exchange,
                symbol=symbol,
                timeframe=timeframe,
                data=data,
                indicators=indicators,
            )

            if signal is None or signal.decision.value == "HOLD":
                continue

            if self._context:
                self._context.total_signals_processed += 1

            # 4. Risk check
            approved = await self._risk.validate_signal(signal)
            if not approved:
                logger.debug(
                    "Signal %s rejected by risk: %s",
                    signal.strategy, signal.reason,
                )
                continue

            # 5. Execute
            try:
                order = await self._execution.execute_signal(
                    signal, mode=self._config.environment
                )
                if self._context:
                    self._context.total_orders_submitted += 1

                logger.info(
                    "Executed %s %s %s %s @ %s",
                    signal.strategy, signal.decision.value,
                    signal.symbol, order.quantity, order.average_fill_price,
                )

                # 6. Portfolio snapshot
                await self._portfolio.take_snapshot()

            except Exception:
                logger.exception(
                    "Failed to execute signal %s %s",
                    signal.strategy, signal.decision.value,
                )
                if self._context:
                    self._context.total_errors += 1
