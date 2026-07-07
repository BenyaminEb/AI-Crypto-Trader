"""Tests for MetricsCollector."""
from __future__ import annotations

from crypto_trader.application.monitoring.metrics_collector import (
    MetricsCollector,
    _percentile,
)


class TestMetricsCollector:
    def test_record_stores_metric_with_tags(self) -> None:
        mc = MetricsCollector()
        mc.record("latency", 12.5, tags={"operation": "submit"})
        metrics = mc.get_metric("latency")
        assert len(metrics) == 1
        assert metrics[0][1] == 12.5

    def test_get_metric_retrieves_by_name(self) -> None:
        mc = MetricsCollector()
        mc.record("latency", 10.0)
        mc.record("latency", 20.0)
        metrics = mc.get_metric("latency")
        assert len(metrics) == 2

    def test_get_metric_unknown_returns_empty(self) -> None:
        mc = MetricsCollector()
        assert mc.get_metric("unknown") == []

    def test_avg_calculation(self) -> None:
        mc = MetricsCollector()
        mc.record("latency", 10.0)
        mc.record("latency", 20.0)
        mc.record("latency", 30.0)
        assert mc.avg("latency", window_seconds=3600) == 20.0

    def test_avg_empty_returns_zero(self) -> None:
        mc = MetricsCollector()
        assert mc.avg("latency") == 0.0

    def test_p95_calculation(self) -> None:
        mc = MetricsCollector()
        for v in range(1, 101):
            mc.record("latency", float(v))
        p95 = mc.p95("latency", window_seconds=3600)
        assert 94.0 <= p95 <= 96.0

    def test_p99_calculation(self) -> None:
        mc = MetricsCollector()
        for v in range(1, 101):
            mc.record("latency", float(v))
        p99 = mc.p99("latency", window_seconds=3600)
        assert 98.0 <= p99 <= 100.0

    def test_p95_empty_returns_zero(self) -> None:
        mc = MetricsCollector()
        assert mc.p95("latency") == 0.0

    def test_reset_clears_data(self) -> None:
        mc = MetricsCollector()
        mc.record("latency", 10.0)
        mc.reset()
        assert mc.get_metric("latency") == []

    def test_multiple_metrics_with_same_name(self) -> None:
        mc = MetricsCollector()
        mc.record("latency", 10.0)
        mc.record("latency", 20.0)
        mc.record("latency", 30.0)
        metrics = mc.get_metric("latency")
        values = [v for _, v in metrics]
        assert values == [10.0, 20.0, 30.0]


class TestPercentile:
    def test_empty(self) -> None:
        assert _percentile([], 95) == 0.0

    def test_single_value(self) -> None:
        assert _percentile([42.0], 95) == 42.0

    def test_exact_values(self) -> None:
        values = [float(i) for i in range(1, 101)]
        p95 = _percentile(values, 95)
        assert 94.0 <= p95 <= 96.0
