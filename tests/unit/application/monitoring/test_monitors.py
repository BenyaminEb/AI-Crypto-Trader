"""Tests for resource monitors."""
from __future__ import annotations

from crypto_trader.application.monitoring.monitors import (
    CPUMonitor,
    EventMonitor,
    LatencyMonitor,
    MemoryMonitor,
    QueueMonitor,
)


class TestCPUMonitor:
    def test_sample_returns_float(self) -> None:
        m = CPUMonitor()
        val = m.sample()
        assert isinstance(val, float)

    def test_avg_works(self) -> None:
        m = CPUMonitor()
        m.sample()
        m.sample()
        val = m.avg()
        assert isinstance(val, float)


class TestMemoryMonitor:
    def test_sample_returns_float(self) -> None:
        m = MemoryMonitor()
        val = m.sample()
        assert isinstance(val, float)

    def test_peak(self) -> None:
        m = MemoryMonitor()
        assert m.peak() == 0.0


class TestLatencyMonitor:
    def test_record_and_avg(self) -> None:
        m = LatencyMonitor()
        m.record("submit", 10.0)
        m.record("submit", 20.0)
        assert m.avg("submit") == 15.0

    def test_avg_empty(self) -> None:
        m = LatencyMonitor()
        assert m.avg("nonexistent") == 0.0

    def test_p95(self) -> None:
        m = LatencyMonitor()
        for v in range(1, 101):
            m.record("submit", float(v))
        p95 = m.p95("submit")
        assert 94.0 <= p95 <= 96.0

    def test_p95_empty(self) -> None:
        m = LatencyMonitor()
        assert m.p95("nonexistent") == 0.0

    def test_p99(self) -> None:
        m = LatencyMonitor()
        for v in range(1, 101):
            m.record("submit", float(v))
        p99 = m.p99("submit")
        assert 98.0 <= p99 <= 100.0

    def test_p99_empty(self) -> None:
        m = LatencyMonitor()
        assert m.p99("nonexistent") == 0.0


class TestQueueMonitor:
    def test_record_and_avg_size(self) -> None:
        m = QueueMonitor()
        m.record_size("orders", 5)
        m.record_size("orders", 10)
        m.record_size("orders", 15)
        assert m.avg_size("orders") == 10.0

    def test_avg_size_empty(self) -> None:
        m = QueueMonitor()
        assert m.avg_size("nonexistent") == 0.0

    def test_peak_size(self) -> None:
        m = QueueMonitor()
        m.record_size("orders", 5)
        m.record_size("orders", 15)
        m.record_size("orders", 10)
        assert m.peak_size("orders") == 15

    def test_peak_size_empty(self) -> None:
        m = QueueMonitor()
        assert m.peak_size("nonexistent") == 0


class TestEventMonitor:
    def test_record_event_and_count(self) -> None:
        m = EventMonitor()
        m.record_event("order_submitted")
        m.record_event("order_submitted")
        m.record_event("order_filled")
        assert m.count("order_submitted") == 2
        assert m.count("order_filled") == 1

    def test_count_unknown_returns_zero(self) -> None:
        m = EventMonitor()
        assert m.count("unknown") == 0

    def test_rate(self) -> None:
        m = EventMonitor()
        m.record_event("order_submitted")
        rate = m.rate("order_submitted", window_seconds=60)
        assert rate > 0.0

    def test_rate_empty(self) -> None:
        m = EventMonitor()
        assert m.rate("unknown") == 0.0
