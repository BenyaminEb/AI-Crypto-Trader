"""Optimization engine — runs parameter optimization jobs.

Supports grid search, random search, and a Bayesian stub (random sampling).
"""
from __future__ import annotations

import math
import random
import time
from decimal import Decimal
from typing import Any

from crypto_trader.application.backtesting.base import BacktestConfig, BacktestResult
from crypto_trader.application.backtesting.engine import BacktestEngine
from crypto_trader.application.optimization.base import (
    OptimizationJob,
    OptimizationReport,
    OptimizationResult,
)
from crypto_trader.application.optimization.objectives import ObjectiveFunctions
from crypto_trader.application.optimization.space import ParameterGenerator


class Optimizer:
    """Run parameter optimization over a strategy's parameter space."""

    def __init__(self, backtest_engine: BacktestEngine) -> None:
        self._backtest_engine = backtest_engine

    async def run(self, job: OptimizationJob) -> OptimizationReport:
        """Run optimization based on method."""
        method_map = {
            "grid": self.grid_search,
            "random": self.random_search,
            "bayesian": self.bayesian_search,
        }
        runner = method_map.get(job.method)
        if runner is None:
            raise ValueError(f"Unknown optimization method: {job.method}")

        return await runner(job)

    async def grid_search(self, job: OptimizationJob) -> OptimizationReport:
        """Exhaustive grid search over parameter space."""
        start = time.monotonic()
        combinations = ParameterGenerator.expand_grid(job.parameters)
        total = len(combinations)

        results: list[OptimizationResult] = []
        for idx, params in enumerate(combinations):
            bt_result = await self._run_backtest(job, params)
            obj_val = ObjectiveFunctions.compute(bt_result, job.objective)
            results.append(
                OptimizationResult(
                    parameters=params,
                    objective_value=obj_val,
                    performance=bt_result.performance,
                    iteration=idx + 1,
                )
            )

        duration = time.monotonic() - start
        return self._build_report(job, results, total, duration)

    async def random_search(
        self, job: OptimizationJob, max_iterations: int | None = None
    ) -> OptimizationReport:
        """Random search with limited iterations."""
        max_iter = max_iterations or job.max_iterations or 100
        start = time.monotonic()

        combinations = ParameterGenerator.expand_random(job.parameters, max_iter)

        results: list[OptimizationResult] = []
        for idx, params in enumerate(combinations):
            bt_result = await self._run_backtest(job, params)
            obj_val = ObjectiveFunctions.compute(bt_result, job.objective)
            results.append(
                OptimizationResult(
                    parameters=params,
                    objective_value=obj_val,
                    performance=bt_result.performance,
                    iteration=idx + 1,
                )
            )

        duration = time.monotonic() - start
        return self._build_report(job, results, len(results), duration)

    async def bayesian_search(
        self, job: OptimizationJob, max_iterations: int | None = None
    ) -> OptimizationReport:
        """Bayesian optimization stub — random sampling placeholder."""
        max_iter = max_iterations or job.max_iterations or 100
        start = time.monotonic()

        # Initial random exploration
        init_samples = min(20, max_iter)
        combinations = ParameterGenerator.expand_random(job.parameters, max_iter)

        results: list[OptimizationResult] = []
        for idx, params in enumerate(combinations[:init_samples]):
            bt_result = await self._run_backtest(job, params)
            obj_val = ObjectiveFunctions.compute(bt_result, job.objective)
            results.append(
                OptimizationResult(
                    parameters=params,
                    objective_value=obj_val,
                    performance=bt_result.performance,
                    iteration=idx + 1,
                )
            )

        # Remaining iterations — random sampling as placeholder
        remaining = max_iter - init_samples
        if remaining > 0 and len(job.parameters) > 0:
            extra = ParameterGenerator.expand_random(job.parameters, remaining)
            for idx, params in enumerate(extra, start=init_samples + 1):
                bt_result = await self._run_backtest(job, params)
                obj_val = ObjectiveFunctions.compute(bt_result, job.objective)
                results.append(
                    OptimizationResult(
                        parameters=params,
                        objective_value=obj_val,
                        performance=bt_result.performance,
                        iteration=idx,
                    )
                )

        duration = time.monotonic() - start
        return self._build_report(job, results, len(results), duration)

    async def _run_backtest(
        self, job: OptimizationJob, params: dict[str, Any]
    ) -> BacktestResult:
        """Execute a single backtest with the given parameters."""
        return await self._backtest_engine.run(
            config=job.backtest_config,
            strategy_name=job.strategy_name,
            params=params,
        )

    def _build_report(
        self,
        job: OptimizationJob,
        results: list[OptimizationResult],
        total_evaluations: int,
        duration_seconds: float,
    ) -> OptimizationReport:
        """Build final report from results, finding best by objective value."""
        best: OptimizationResult | None = None
        for r in results:
            if best is None or r.objective_value > best.objective_value:
                best = r

        return OptimizationReport(
            job=job,
            results=tuple(results),
            best_result=best,
            total_evaluations=total_evaluations,
            duration_seconds=duration_seconds,
        )
