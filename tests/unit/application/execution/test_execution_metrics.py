"""Tests for ExecutionMetrics."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.execution.execution_metrics import (
    ExecutionMetrics,
)


class TestExecutionMetrics:
    def test_empty_initial_state(self) -> None:
        m = ExecutionMetrics()
        assert m.avg_order_latency() == 0.0
        assert m.p95_order_latency() == 0.0
        assert m.p99_order_latency() == 0.0
        assert m.total_fill_volume() == Decimal("0")
        summary = m.summary()
        assert summary["avg_latency_ms"] == 0.0
        assert summary["total_fill_volume"] == "0"

    def test_record_order_latency(self) -> None:
        m = ExecutionMetrics()
        m.record_order_latency(10.0)
        m.record_order_latency(20.0)
        m.record_order_latency(30.0)
        assert m.avg_order_latency() == 20.0

    def test_p95_p99_calculation(self) -> None:
        m = ExecutionMetrics()
        latencies = [float(i) for i in range(1, 101)]  # 1..100
        for l in latencies:
            m.record_order_latency(l)
        # P95 should be ~95
        assert 94.0 <= m.p95_order_latency() <= 96.0
        # P99 should be ~99
        assert 98.0 <= m.p99_order_latency() <= 100.0

    def test_record_fill(self) -> None:
        m = ExecutionMetrics()
        m.record_fill(Decimal("0.1"))
        m.record_fill(Decimal("0.2"))
        m.record_fill(Decimal("0.3"))
        assert m.total_fill_volume() == Decimal("0.6")

    def test_reset_clears_all_data(self) -> None:
        m = ExecutionMetrics()
        m.record_order_latency(10.0)
        m.record_fill(Decimal("0.5"))
        m.reset()
        assert m.avg_order_latency() == 0.0
        assert m.total_fill_volume() == Decimal("0")
        assert m.summary()["fill_count"] == 0
        assert m.summary()["latency_samples"] == 0

    def test_summary_format(self) -> None:
        m = ExecutionMetrics()
        m.record_order_latency(15.0)
        m.record_fill(Decimal("0.1"))
        summary = m.summary()
        assert isinstance(summary["avg_latency_ms"], float)
        assert isinstance(summary["p95_latency_ms"], float)
        assert isinstance(summary["p99_latency_ms"], float)
        assert isinstance(summary["total_fill_volume"], str)
        assert isinstance(summary["fill_count"], int)
        assert isinstance(summary["latency_samples"], int)

    def test_single_latency(self) -> None:
        m = ExecutionMetrics()
        m.record_order_latency(42.0)
        assert m.p95_order_latency() == 42.0
        assert m.p99_order_latency() == 42.0

    def test_exact_percentile_values(self) -> None:
        m = ExecutionMetrics()
        for i in range(1, 21):
            m.record_order_latency(float(i))
        # 20 samples, P95 = 19.0, P99 = 19.8 (linear interpolation)
        p95 = m.p95_order_latency()
        p99 = m.p99_order_latency()
        assert 18.0 <= p95 <= 20.0
        assert 19.0 <= p99 <= 20.0
