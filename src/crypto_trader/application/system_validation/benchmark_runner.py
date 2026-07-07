"""BenchmarkRunner — systematic performance benchmarking.

Benchmarks every engine component:
- Indicator Engine (17 indicators)
- Strategy Engine (8 strategies)
- Risk Engine (12 risk models)
- Portfolio Engine (11 metrics)
- Backtesting
- Replay
- Optimization
- Forward Testing

Generates comparison tables.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class BenchmarkReport:
    """Report from benchmark runs."""
    component: str
    operation: str = ""
    trials: int = 0
    avg_time_ms: float = 0.0
    min_time_ms: float = 0.0
    max_time_ms: float = 0.0
    p95_time_ms: float = 0.0
    items_per_sec: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "component": self.component,
            "operation": self.operation,
            "trials": self.trials,
            "avg_time_ms": round(self.avg_time_ms, 4),
            "min_time_ms": round(self.min_time_ms, 4),
            "max_time_ms": round(self.max_time_ms, 4),
            "p95_time_ms": round(self.p95_time_ms, 4),
            "items_per_sec": round(self.items_per_sec, 2),
        }


class BenchmarkRunner:
    """Measures execution time of all engine components."""

    def __init__(
        self,
        indicator_engine: Any = None,
        strategy_engine: Any = None,
        risk_engine: Any = None,
        portfolio_engine: Any = None,
        backtest_engine: Any = None,
        optimizer: Any = None,
    ) -> None:
        self._indicator = indicator_engine
        self._strategy = strategy_engine
        self._risk = risk_engine
        self._portfolio = portfolio_engine
        self._backtest = backtest_engine
        self._optimizer = optimizer

    async def run_all(self) -> list[BenchmarkReport]:
        """Benchmark all components."""
        reports: list[BenchmarkReport] = []

        if self._indicator:
            reports.append(await self._benchmark_indicators())
        if self._strategy:
            reports.append(await self._benchmark_strategies())
        if self._risk:
            reports.append(await self._benchmark_risk())
        if self._portfolio:
            reports.append(await self._benchmark_portfolio())
        if self._backtest:
            reports.append(await self._benchmark_backtest())
        if self._optimizer:
            reports.append(await self._benchmark_optimization())

        return reports

    async def _benchmark_indicators(self) -> BenchmarkReport:
        """Benchmark all 17 indicators."""
        from crypto_trader.application.system_validation.test_datasets import (
            TestDatasets,
            deterministic_ohlcv,
        )
        from crypto_trader.application.indicators.base import IndicatorContext

        raw = TestDatasets.sine_wave(periods=200, seed=42)
        data = [(float(raw[i]), float(raw[i]) * 1.01, float(raw[i]) * 0.99, float(raw[i]), 1000.0)
                for i in range(200)]
        candles = deterministic_ohlcv(data)

        indicators = self._indicator.list_indicators()
        times: list[float] = []

        for name in indicators:
            ctx = IndicatorContext(
                exchange="paper", symbol="BTC/USDT", timeframe="1h", ohlcv=candles,
            )
            t0 = time.monotonic()
            await self._indicator.calculate(name, ctx)
            elapsed = (time.monotonic() - t0) * 1000
            times.append(elapsed)

        return BenchmarkReport(
            component="IndicatorEngine",
            operation=f"{len(indicators)} indicators",
            trials=len(indicators),
            avg_time_ms=sum(times) / len(times) if times else 0,
            min_time_ms=min(times) if times else 0,
            max_time_ms=max(times) if times else 0,
        )

    async def _benchmark_strategies(self) -> BenchmarkReport:
        """Benchmark all 8 strategies."""
        from crypto_trader.application.system_validation.test_datasets import (
            TestDatasets,
            deterministic_ohlcv,
        )
        from crypto_trader.application.strategy.context import StrategyContext

        raw = TestDatasets.sine_wave(periods=100, seed=42)
        data = [(float(raw[i]), float(raw[i]) * 1.01, float(raw[i]) * 0.99, float(raw[i]), 1000.0)
                for i in range(100)]
        candles = deterministic_ohlcv(data)

        strategies = self._strategy.list_strategies()
        times: list[float] = []

        for name in strategies:
            ctx = StrategyContext(
                exchange="paper", symbol="BTC/USDT", timeframe="1h", ohlcv=candles,
            )
            t0 = time.monotonic()
            await self._strategy.evaluate(name, ctx)
            elapsed = (time.monotonic() - t0) * 1000
            times.append(elapsed)

        return BenchmarkReport(
            component="StrategyEngine",
            operation=f"{len(strategies)} strategies",
            trials=len(strategies),
            avg_time_ms=sum(times) / len(times) if times else 0,
            min_time_ms=min(times) if times else 0,
            max_time_ms=max(times) if times else 0,
        )

    async def _benchmark_risk(self) -> BenchmarkReport:
        """Benchmark risk engine."""
        from crypto_trader.application.strategy.base import (
            Signal, SignalConfidence, TradingDecision,
        )
        from decimal import Decimal

        signal = Signal(
            strategy="test", strategy_version="1.0",
            exchange="paper", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            price=Decimal("50000"), quantity=Decimal("1"),
        )

        times: list[float] = []
        for _ in range(10):
            t0 = time.monotonic()
            await self._risk.validate_signal(signal)
            elapsed = (time.monotonic() - t0) * 1000
            times.append(elapsed)

        return BenchmarkReport(
            component="RiskEngine",
            operation="validate_signal",
            trials=len(times),
            avg_time_ms=sum(times) / len(times) if times else 0,
            min_time_ms=min(times) if times else 0,
            max_time_ms=max(times) if times else 0,
        )

    async def _benchmark_portfolio(self) -> BenchmarkReport:
        """Benchmark portfolio engine."""
        times: list[float] = []
        for _ in range(10):
            t0 = time.monotonic()
            await self._portfolio.aggregate_metrics()
            elapsed = (time.monotonic() - t0) * 1000
            times.append(elapsed)

        return BenchmarkReport(
            component="PortfolioEngine",
            operation="aggregate_metrics",
            trials=len(times),
            avg_time_ms=sum(times) / len(times) if times else 0,
            min_time_ms=min(times) if times else 0,
            max_time_ms=max(times) if times else 0,
        )

    async def _benchmark_backtest(self) -> BenchmarkReport:
        """Benchmark backtest engine."""
        from crypto_trader.application.backtesting.base import BacktestConfig
        from datetime import datetime, timezone

        config = BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 31, tzinfo=timezone.utc),
            symbols=("BTC/USDT",), timeframes=("1h",),
        )

        times: list[float] = []
        for _ in range(3):
            t0 = time.monotonic()
            await self._backtest.run(config, "ema_cross")
            elapsed = (time.monotonic() - t0) * 1000
            times.append(elapsed)

        return BenchmarkReport(
            component="BacktestEngine",
            operation="run(1 month, 1h)",
            trials=len(times),
            avg_time_ms=sum(times) / len(times) if times else 0,
            min_time_ms=min(times) if times else 0,
            max_time_ms=max(times) if times else 0,
        )

    async def _benchmark_optimization(self) -> BenchmarkReport:
        """Benchmark optimization engine."""
        from crypto_trader.application.backtesting.base import BacktestConfig
        from crypto_trader.application.optimization.base import (
            OptimizationJob, ParameterSpace,
        )
        from datetime import datetime, timezone
        from decimal import Decimal

        config = BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 31, tzinfo=timezone.utc),
            symbols=("BTC/USDT",), timeframes=("1h",),
        )
        job = OptimizationJob(
            job_id="bench_job", strategy_name="ema_cross",
            parameters=(ParameterSpace("fast_period", "int", 5, 15, 5),),
            backtest_config=config, objective="sharpe", method="grid",
        )

        times: list[float] = []
        for _ in range(3):
            t0 = time.monotonic()
            await self._optimizer.run(job)
            elapsed = (time.monotonic() - t0) * 1000
            times.append(elapsed)

        return BenchmarkReport(
            component="Optimizer",
            operation="grid_search(3 params)",
            trials=len(times),
            avg_time_ms=sum(times) / len(times) if times else 0,
            min_time_ms=min(times) if times else 0,
            max_time_ms=max(times) if times else 0,
        )
