"""WalkForwardEngine — runs walk-forward analysis across rolling windows."""
from __future__ import annotations

import math
import time
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from statistics import stdev
from typing import Any

from crypto_trader.application.backtesting.base import BacktestConfig, BacktestResult
from crypto_trader.application.backtesting.engine import BacktestEngine
from crypto_trader.application.optimization.base import (
    OptimizationJob,
    ParameterSpace,
)
from crypto_trader.application.optimization.engine import Optimizer
from crypto_trader.application.walkforward.base import (
    WalkForwardResult,
    WalkForwardReport,
    WalkForwardWindow,
)
from crypto_trader.application.walkforward.window import WindowGenerator


class WalkForwardEngine:
    """Orchestrates walk-forward analysis over rolling train/test windows.

    For each window:
      1. Optimize parameters on train period → best params
      2. Backtest with best params on test period
      3. Compare train vs test performance → overfitting score
    """

    def __init__(
        self, backtest_engine: BacktestEngine, optimizer: Optimizer
    ) -> None:
        self._backtest_engine = backtest_engine
        self._optimizer = optimizer

    async def analyze(
        self,
        strategy_name: str,
        base_params: dict[str, Any],
        parameter_spaces: tuple[ParameterSpace, ...],
        config: BacktestConfig,
        objective: str = "sharpe",
        train_duration_days: int = 90,
        test_duration_days: int = 30,
        step_days: int = 30,
    ) -> WalkForwardReport:
        """Run walk-forward analysis over rolling windows."""
        start = time.monotonic()

        # 1. Generate windows
        windows = WindowGenerator.generate(
            start_date=config.start_date,
            end_date=config.end_date,
            train_duration_days=train_duration_days,
            test_duration_days=test_duration_days,
            step_days=step_days,
        )

        if not windows:
            raise ValueError(
                f"No windows fit in date range "
                f"{config.start_date} → {config.end_date} "
                f"with train={train_duration_days}d, test={test_duration_days}d"
            )

        results: list[WalkForwardResult] = []
        train_windows_list: list[WalkForwardWindow] = []
        test_windows_list: list[WalkForwardWindow] = []

        for window in windows:
            # 2a. Train config
            train_config = replace(
                config,
                start_date=window.train_start,
                end_date=window.train_end,
            )

            # 2b. Run optimization on train window
            job = OptimizationJob(
                job_id=f"wf_{window.window_index}_train",
                strategy_name=strategy_name,
                parameters=parameter_spaces,
                backtest_config=train_config,
                objective=objective,
                method="grid",
            )

            opt_report = await self._optimizer.run(job)
            best_params = (
                dict(opt_report.best_result.parameters)
                if opt_report.best_result
                else dict(base_params)
            )

            # Merge base params with optimal
            merged_params = dict(base_params)
            merged_params.update(best_params)

            # 2c. Test config
            test_config = replace(
                config,
                start_date=window.test_start,
                end_date=window.test_end,
            )

            # 2d. Backtest with optimal params on test window
            test_result = await self._backtest_engine.run(
                config=test_config,
                strategy_name=strategy_name,
                params=merged_params,
            )

            # 2e. Re-run train backtest with optimal params for comparison
            train_result = await self._backtest_engine.run(
                config=train_config,
                strategy_name=strategy_name,
                params=merged_params,
            )

            # Build performance dicts
            train_perf = (
                _perf_to_dict(train_result.performance)
                if train_result.performance
                else {}
            )
            test_perf = (
                _perf_to_dict(test_result.performance)
                if test_result.performance
                else {}
            )

            wf_result = WalkForwardResult(
                window=window,
                train_result=train_result,
                test_result=test_result,
                optimal_params=merged_params,
                train_performance=train_perf,
                test_performance=test_perf,
            )

            results.append(wf_result)
            train_windows_list.append(window)
            test_windows_list.append(window)

        # 3. Compute overfitting score
        overfitting_score, param_stability = self.compute_overfitting(results)

        # Compute avg metrics
        train_metric_values = _extract_metric(results, "train", objective)
        test_metric_values = _extract_metric(results, "test", objective)
        avg_train = (
            sum(train_metric_values) / len(train_metric_values)
            if train_metric_values
            else Decimal("0")
        )
        avg_test = (
            sum(test_metric_values) / len(test_metric_values)
            if test_metric_values
            else Decimal("0")
        )

        duration = time.monotonic() - start

        return WalkForwardReport(
            strategy_name=strategy_name,
            windows=tuple(results),
            train_windows=tuple(train_windows_list),
            test_windows=tuple(test_windows_list),
            avg_train_metric=avg_train,
            avg_test_metric=avg_test,
            overfitting_score=overfitting_score,
            parameter_stability=param_stability,
            total_duration_seconds=duration,
        )

    def compute_overfitting(
        self,
        results: list[WalkForwardResult],
    ) -> tuple[Decimal, dict[str, Decimal]]:
        """Compute overfitting score (0-100).

        0 = perfect generalization (train = test)
        100 = extreme overfitting (train high, test low)

        Also compute parameter stability (stddev of numeric params across windows).
        """
        if not results:
            return Decimal("0"), {}

        # Collect train/test metric differences
        diffs: list[Decimal] = []
        for r in results:
            train_perf = r.train_performance
            test_perf = r.test_performance

            # Use sharpe as primary metric, fall back to total_return_pct
            train_val = _safe_perf_value(train_perf, "sharpe_ratio")
            test_val = _safe_perf_value(test_perf, "sharpe_ratio")

            if train_val is not None and test_val is not None:
                diff = train_val - test_val
            else:
                train_val = _safe_perf_value(train_perf, "total_return_pct")
                test_val = _safe_perf_value(test_perf, "total_return_pct")
                if train_val is not None and test_val is not None:
                    diff = train_val - test_val
                else:
                    diff = Decimal("0")

            # Clamp: negative diffs mean test outperformed train → not overfitting
            if diff < Decimal("0"):
                diff = Decimal("0")
            diffs.append(diff)

        # Normalize to 0-100 scale
        # Score = average percentage gap relative to train performance
        total_score = Decimal("0")
        for i, r in enumerate(results):
            train_val = _safe_perf_value(
                r.train_performance, "sharpe_ratio"
            ) or _safe_perf_value(r.train_performance, "total_return_pct")
            denom = abs(train_val) if train_val and train_val != Decimal("0") else Decimal("1")
            ratio = diffs[i] / denom
            # Convert to percentage, cap at 100
            score_part = min(ratio * Decimal("100"), Decimal("100"))
            total_score += score_part

        overfitting_score = (
            total_score / Decimal(str(len(results)))
            if results
            else Decimal("0")
        )

        # Parameter stability: stddev of numeric params across windows
        param_stability: dict[str, Decimal] = {}
        param_values: dict[str, list[float]] = {}

        for r in results:
            for pname, pval in r.optimal_params.items():
                if isinstance(pval, (int, float)):
                    param_values.setdefault(pname, []).append(float(pval))
                elif isinstance(pval, Decimal):
                    param_values.setdefault(pname, []).append(float(pval))

        for pname, vals in param_values.items():
            if len(vals) > 1:
                try:
                    std = stdev(vals)
                    param_stability[pname] = Decimal(str(round(std, 6)))
                except Exception:
                    param_stability[pname] = Decimal("0")
            else:
                param_stability[pname] = Decimal("0")

        return overfitting_score, param_stability


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _perf_to_dict(perf: Any) -> dict[str, str]:
    """Convert a PerformanceReport attributes to string dict."""
    d: dict[str, str] = {}
    for attr in (
        "total_return",
        "total_return_pct",
        "annualized_return",
        "max_drawdown",
        "max_drawdown_pct",
        "sharpe_ratio",
        "sortino_ratio",
        "win_rate",
        "profit_factor",
        "total_trades",
    ):
        val = getattr(perf, attr, None)
        if val is not None:
            d[attr] = str(val)
    return d


def _safe_perf_value(
    perf: dict[str, str], key: str
) -> Decimal | None:
    """Parse a perf dict value back to Decimal."""
    raw = perf.get(key)
    if raw is None:
        return None
    try:
        return Decimal(raw)
    except Exception:
        return None


def _extract_metric(
    results: list[WalkForwardResult],
    side: str,
    objective: str,
) -> list[Decimal]:
    """Extract objective metric from train or test perf dicts."""
    # Map objective names to perf dict keys
    key_map = {
        "sharpe": "sharpe_ratio",
        "sortino": "sortino_ratio",
        "pnl": "total_return",
        "profit_factor": "profit_factor",
        "win_rate": "win_rate",
        "max_drawdown": "max_drawdown_pct",
    }
    perf_key = key_map.get(objective, "sharpe_ratio")

    values: list[Decimal] = []
    for r in results:
        perf = r.train_performance if side == "train" else r.test_performance
        val = _safe_perf_value(perf, perf_key)
        if val is not None:
            values.append(val)
    return values
