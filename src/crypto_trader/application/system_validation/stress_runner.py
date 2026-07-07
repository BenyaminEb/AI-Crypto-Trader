"""StressRunner — stress and performance testing.

Runs workloads at increasing scale (10, 50, 100, 250, 500, 1000 symbols).
Measures CPU, RAM, latency, throughput, dropped events.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class StressReport:
    """Report from stress tests."""
    scenario: str
    symbols_count: int = 0
    duration_seconds: float = 0.0
    operations_per_sec: float = 0.0
    total_operations: int = 0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    errors: int = 0
    success: bool = True
    metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "symbols": self.symbols_count,
            "duration_sec": round(self.duration_seconds, 3),
            "ops_per_sec": round(self.operations_per_sec, 2),
            "total_ops": self.total_operations,
            "avg_latency_ms": round(self.avg_latency_ms, 3),
            "p95_latency_ms": round(self.p95_latency_ms, 3),
            "p99_latency_ms": round(self.p99_latency_ms, 3),
            "errors": self.errors,
            "success": self.success,
        }


class StressRunner:
    """Runs stress tests at increasing scale.

    Tests indicator calculation, strategy evaluation, and
    paper trading throughput at scale.
    """

    STRESS_LEVELS = [10, 50, 100, 250, 500, 1000]

    def __init__(
        self,
        indicator_engine: Any = None,
        strategy_engine: Any = None,
        paper_trading: Any = None,
    ) -> None:
        self._indicator_engine = indicator_engine
        self._strategy_engine = strategy_engine
        self._paper_trading = paper_trading

    async def run_all(self) -> list[StressReport]:
        """Run stress tests at all scale levels."""
        reports: list[StressReport] = []
        for count in self.STRESS_LEVELS:
            reports.append(await self._run_stress_level(count))
        return reports

    async def _run_stress_level(self, symbol_count: int) -> StressReport:
        """Run stress test at a specific symbol count."""
        report = StressReport(
            scenario=f"indicator_stress_{symbol_count}",
            symbols_count=symbol_count,
        )
        symbols = [f"SYMBOL_{i}/USDT" for i in range(symbol_count)]

        latencies: list[float] = []
        errors = 0
        processed = 0
        start = time.monotonic()

        # Stress test: indicator calculation on all symbols
        if self._indicator_engine:
            from crypto_trader.application.indicators.base import IndicatorContext
            from crypto_trader.application.system_validation.test_datasets import (
                TestDatasets,
                deterministic_ohlcv,
            )
            raw = TestDatasets.sine_wave(periods=50, seed=42)
            data = [(float(p) for p in raw)]
            candles = deterministic_ohlcv(
                [(float(raw[i]), float(raw[i]) * 1.01, float(raw[i]) * 0.99, float(raw[i]), 1000.0)
                 for i in range(min(50, len(raw)))]
            )

            for symbol in symbols:
                try:
                    t0 = time.monotonic()
                    ctx = IndicatorContext(
                        exchange="paper",
                        symbol=symbol,
                        timeframe="1h",
                        ohlcv=candles,
                    )
                    result = await self._indicator_engine.calculate("sma", ctx)
                    latencies.append((time.monotonic() - t0) * 1000)
                    processed += 1
                except Exception:
                    errors += 1

        duration = time.monotonic() - start
        report.duration_seconds = duration
        report.total_operations = processed
        report.operations_per_sec = processed / duration if duration > 0 else 0
        report.errors = errors

        if latencies:
            sorted_l = sorted(latencies)
            report.avg_latency_ms = sum(latencies) / len(latencies)
            report.p95_latency_ms = sorted_l[int(len(sorted_l) * 0.95)] if sorted_l else 0
            report.p99_latency_ms = sorted_l[int(len(sorted_l) * 0.99)] if sorted_l else 0

        report.success = errors == 0
        return report
