"""BacktestRunner — manages multiple backtest executions.

Sequential and parallel (sequential-within-thread) execution modes.
Returns collections of BacktestResult.
"""
from __future__ import annotations

from typing import Any

from crypto_trader.application.backtesting.base import BacktestConfig, BacktestResult
from crypto_trader.application.backtesting.engine import BacktestEngine


class BacktestRunner:
    """Manages execution of one or more backtest runs.

    Pass in a configured BacktestEngine. Use ``run`` for sequential
    execution and ``run_parallel`` for concurrent (asyncio) execution.
    """

    def __init__(self, engine: BacktestEngine) -> None:
        self._engine = engine

    @property
    def engine(self) -> BacktestEngine:
        return self._engine

    async def run(
        self,
        config: BacktestConfig,
        strategies: list[tuple[str, dict[str, Any] | None]],
    ) -> list[BacktestResult]:
        """Run backtests sequentially for each strategy.

        Args:
            config: Shared backtest configuration.
            strategies: List of (strategy_name, params_or_None) tuples.

        Returns:
            List of BacktestResult in the same order as *strategies*.
        """
        results: list[BacktestResult] = []
        for name, params in strategies:
            result = await self._engine.run(config, name, params)
            results.append(result)
        return results

    async def run_parallel(
        self,
        config: BacktestConfig,
        strategies: list[tuple[str, dict[str, Any] | None]],
    ) -> list[BacktestResult]:
        """Run backtests concurrently via asyncio.gather.

        Each strategy is evaluated independently. Errors from individual
        runs are captured and surfaced in the result order.

        Args:
            config: Shared backtest configuration.
            strategies: List of (strategy_name, params_or_None) tuples.

        Returns:
            List of BacktestResult in the same order as *strategies*.
        """
        import asyncio

        async def _run_one(name: str, params: dict[str, Any] | None) -> BacktestResult:
            return await self._engine.run(config, name, params)

        tasks = [_run_one(name, params) for name, params in strategies]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        final: list[BacktestResult] = []
        for i, res in enumerate(results):
            if isinstance(res, Exception):
                raise RuntimeError(
                    f"Backtest failed for strategy '{strategies[i][0]}': {res}"
                ) from res
            final.append(res)
        return final
