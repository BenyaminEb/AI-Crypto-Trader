"""Tests for performance_metrics module — PerformanceMetrics, LatencyProfiler, MemoryProfiler."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from crypto_trader.application.system_validation.performance_metrics import (
    LatencyProfiler,
    MemoryProfiler,
    PerformanceMetrics,
)


class TestPerformanceMetrics:
    """Test PerformanceMetrics dataclass."""

    def test_default_values(self):
        m = PerformanceMetrics()
        assert m.avg_latency_ms == 0.0
        assert m.p50_latency_ms == 0.0
        assert m.p95_latency_ms == 0.0
        assert m.p99_latency_ms == 0.0
        assert m.peak_ram_mb == 0.0
        assert m.avg_ram_mb == 0.0
        assert m.peak_cpu_percent == 0.0
        assert m.avg_cpu_percent == 0.0
        assert m.events_per_sec == 0.0
        assert m.items_per_sec == 0.0
        assert m.total_duration_sec == 0.0
        assert m.total_items == 0
        assert m.sample_count == 0
        assert m.dimensions == {}

    def test_custom_values(self):
        m = PerformanceMetrics(
            avg_latency_ms=1.5, p50_latency_ms=1.0, p95_latency_ms=3.0,
            peak_ram_mb=256.0, events_per_sec=100.0,
        )
        assert m.avg_latency_ms == 1.5
        assert m.p50_latency_ms == 1.0
        assert m.p95_latency_ms == 3.0
        assert m.peak_ram_mb == 256.0
        assert m.events_per_sec == 100.0

    def test_to_dict_format(self):
        m = PerformanceMetrics(
            avg_latency_ms=1.23456,
            p50_latency_ms=1.0,
            p95_latency_ms=2.5,
            p99_latency_ms=5.0,
            peak_ram_mb=128.456,
            avg_ram_mb=64.789,
            events_per_sec=99.999,
            items_per_sec=50.0,
            total_duration_sec=10.5,
            total_items=500,
        )
        d = m.to_dict()
        assert d["avg_latency_ms"] == 1.235  # rounded to 3
        assert d["p50_latency_ms"] == 1.0
        assert d["peak_ram_mb"] == 128.46  # rounded to 2
        assert d["avg_ram_mb"] == 64.79
        assert d["events_per_sec"] == 100.0  # rounded to 2
        assert d["total_duration_sec"] == 10.5
        assert d["total_items"] == 500

    def test_to_dict_keys(self):
        m = PerformanceMetrics()
        d = m.to_dict()
        expected_keys = {
            "avg_latency_ms", "p50_latency_ms", "p95_latency_ms",
            "p99_latency_ms", "peak_ram_mb", "avg_ram_mb",
            "peak_cpu_percent", "avg_cpu_percent",
            "events_per_sec", "items_per_sec",
            "total_duration_sec", "total_items",
        }
        assert set(d.keys()) == expected_keys

    def test_empty_metrics_defaults(self):
        m = PerformanceMetrics()
        d = m.to_dict()
        assert d["avg_latency_ms"] == 0.0
        assert d["events_per_sec"] == 0.0
        assert d["total_items"] == 0


class TestLatencyProfiler:
    """Test LatencyProfiler start/stop/percentiles."""

    def test_start_stop_records_sample(self):
        p = LatencyProfiler()
        p.start()
        p.stop()
        assert p.count == 1

    def test_multiple_samples(self):
        p = LatencyProfiler()
        for _ in range(5):
            p.start()
            p.stop()
        assert p.count == 5

    def test_avg_ms(self):
        p = LatencyProfiler()
        p._samples = [1.0, 2.0, 3.0]
        assert p.avg_ms() == 2.0

    def test_avg_ms_empty(self):
        p = LatencyProfiler()
        assert p.avg_ms() == 0.0

    def test_p50_ms(self):
        p = LatencyProfiler()
        p._samples = [1.0, 2.0, 3.0, 4.0, 5.0]
        assert p.p50_ms() == 3.0

    def test_p50_ms_empty(self):
        p = LatencyProfiler()
        assert p.p50_ms() == 0.0

    def test_p95_ms(self):
        p = LatencyProfiler()
        samples = list(range(1, 101))
        p._samples = samples
        # idx = int(100 * 0.95) = 95 => sorted_s[95] = 96 (0-indexed)
        assert p.p95_ms() == 96.0

    def test_p95_ms_small_sample(self):
        p = LatencyProfiler()
        p._samples = [1.0, 2.0]
        # idx = int(2 * 0.95) = 1 => sorted_s[1] = 2.0
        assert p.p95_ms() == 2.0

    def test_p95_ms_empty(self):
        p = LatencyProfiler()
        assert p.p95_ms() == 0.0

    def test_p99_ms(self):
        p = LatencyProfiler()
        samples = list(range(1, 101))
        p._samples = samples
        # idx = int(100 * 0.99) = 99 => sorted_s[99] = 100
        assert p.p99_ms() == 100.0

    def test_p99_ms_empty(self):
        p = LatencyProfiler()
        assert p.p99_ms() == 0.0

    def test_min_ms(self):
        p = LatencyProfiler()
        p._samples = [3.0, 1.0, 2.0]
        assert p.min_ms() == 1.0

    def test_min_ms_empty(self):
        p = LatencyProfiler()
        assert p.min_ms() == 0.0

    def test_max_ms(self):
        p = LatencyProfiler()
        p._samples = [3.0, 1.0, 5.0, 2.0]
        assert p.max_ms() == 5.0

    def test_max_ms_empty(self):
        p = LatencyProfiler()
        assert p.max_ms() == 0.0

    def test_by_label(self):
        p = LatencyProfiler()
        p._labels["op_a"] = [1.0, 2.0]
        p._labels["op_b"] = [3.0]
        labels = p.by_label()
        assert labels["op_a"] == [1.0, 2.0]
        assert labels["op_b"] == [3.0]
        assert len(labels) == 2

    def test_by_label_empty(self):
        p = LatencyProfiler()
        assert p.by_label() == {}

    def test_by_label_returns_copy(self):
        p = LatencyProfiler()
        p._labels["x"] = [1.0]
        labels = p.by_label()
        labels["y"] = [2.0]
        assert "y" not in p._labels

    def test_reset_clears_everything(self):
        p = LatencyProfiler()
        p.start("a")
        p.stop("a")
        p.start("b")
        p.stop("b")
        assert p.count == 2
        p.reset()
        assert p.count == 0
        assert p.avg_ms() == 0.0
        assert p.by_label() == {}

    def test_samples_property_returns_copy(self):
        p = LatencyProfiler()
        p._samples = [1.0, 2.0]
        samples = p.samples
        samples.append(3.0)
        assert len(p._samples) == 2

    def test_custom_name(self):
        p = LatencyProfiler(name="my_profiler")
        assert p._name == "my_profiler"

    def test_start_stop_with_label(self):
        p = LatencyProfiler()
        p.start("compute")
        p.stop("compute")
        assert len(p._labels["compute"]) == 1

    def test_stop_without_start(self):
        p = LatencyProfiler()
        elapsed = p.stop("no_start")
        assert elapsed >= 0.0
        assert p.count == 1

    def test_to_metrics(self):
        p = LatencyProfiler()
        p._samples = [1.0, 2.0, 3.0]
        m = p.to_metrics()
        assert isinstance(m, PerformanceMetrics)
        assert m.avg_latency_ms == 2.0
        assert m.p50_latency_ms == 2.0
        assert m.p95_latency_ms == 3.0
        assert m.p99_latency_ms == 3.0
        assert m.sample_count == 3

    def test_to_metrics_empty(self):
        p = LatencyProfiler()
        m = p.to_metrics()
        assert m.avg_latency_ms == 0.0
        assert m.p50_latency_ms == 0.0
        assert m.sample_count == 0

    def test_single_sample_percentiles(self):
        p = LatencyProfiler()
        p._samples = [5.0]
        assert p.avg_ms() == 5.0
        assert p.p50_ms() == 5.0
        assert p.p95_ms() == 5.0
        assert p.p99_ms() == 5.0
        assert p.min_ms() == 5.0
        assert p.max_ms() == 5.0


class TestMemoryProfiler:
    """Test MemoryProfiler with mocked tracemalloc."""

    @pytest.fixture
    def mock_tracemalloc(self):
        with patch(
            "crypto_trader.application.system_validation.performance_metrics.tracemalloc"
        ) as mock:
            mock.is_tracing.return_value = False
            mock.get_traced_memory.return_value = (1024 * 1024, 2 * 1024 * 1024)

            snap_mock = MagicMock()
            snap_mock.statistics.return_value = [
                MagicMock(__str__=lambda s: "/path/file.py:42: size=1000"),
            ]
            mock.take_snapshot.return_value = snap_mock
            yield mock

    def test_start_stop(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()
        assert mp._tracking is True
        mock_tracemalloc.start.assert_called_once()

    def test_start_calls_gc_collect(self, mock_tracemalloc):
        with patch("crypto_trader.application.system_validation.performance_metrics.gc.collect") as gc_mock:
            mp = MemoryProfiler()
            mp.start()
            gc_mock.assert_called_once()

    def test_stop(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()
        mp.stop()
        assert mp._tracking is False
        mock_tracemalloc.stop.assert_called_once()

    def test_stop_without_start(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.stop()
        mp.stop()

    def test_snapshot(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()
        mp.snapshot()
        assert len(mp._snapshots) == 1
        assert mp._count == 1

    def test_snapshot_tracking_false(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.snapshot()
        assert len(mp._snapshots) == 0

    def test_peak_mb(self, mock_tracemalloc):
        mock_tracemalloc.get_traced_memory.return_value = (5 * 1024 * 1024, 10 * 1024 * 1024)
        mp = MemoryProfiler()
        mp.start()
        mp.snapshot()
        assert mp.peak_mb == 5.0

    def test_peak_mb_tracks_highest_current(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (3 * 1024 * 1024, 5 * 1024 * 1024)
        mp.snapshot()

        mock_tracemalloc.get_traced_memory.return_value = (8 * 1024 * 1024, 10 * 1024 * 1024)
        mp.snapshot()

        assert mp.peak_mb == 8.0

    def test_avg_mb(self, mock_tracemalloc):
        mock_tracemalloc.get_traced_memory.return_value = (4 * 1024 * 1024, 8 * 1024 * 1024)
        mp = MemoryProfiler()
        mp.start()
        mp.snapshot()
        assert mp.avg_mb == 4.0

    def test_avg_mb_zero_count(self, mock_tracemalloc):
        mp = MemoryProfiler()
        assert mp.avg_mb == 0.0

    def test_avg_mb_multiple_snapshots(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)
        mp.snapshot()

        mock_tracemalloc.get_traced_memory.return_value = (6 * 1024 * 1024, 8 * 1024 * 1024)
        mp.snapshot()

        assert mp.avg_mb == 4.0

    def test_top_stats(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()
        mp.snapshot()
        stats = mp.top_stats(n=5)
        assert isinstance(stats, list)
        assert len(stats) == 1

    def test_top_stats_no_snapshots(self, mock_tracemalloc):
        mp = MemoryProfiler()
        stats = mp.top_stats()
        assert stats == []

    def test_reset(self, mock_tracemalloc):
        mp = MemoryProfiler()
        mp.start()
        mp.snapshot()
        assert mp._tracking is True
        mp.reset()
        assert mp._tracking is False
        assert mp._count == 0
        assert mp._peak_size == 0
        assert mp._total_size == 0
        assert mp._snapshots == []
        mock_tracemalloc.stop.assert_called()

    def test_current_mb(self, mock_tracemalloc):
        mock_tracemalloc.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)
        mp = MemoryProfiler()
        mp.start()
        assert mp.current_mb == 2.0

    def test_snapshot_exception_handled_gracefully(self, mock_tracemalloc):
        mock_tracemalloc.take_snapshot.side_effect = RuntimeError("boom")
        mp = MemoryProfiler()
        mp.start()
        mp.snapshot()
        assert mp._count == 0

    def test_stop_exception_handled_gracefully(self, mock_tracemalloc):
        mock_tracemalloc.stop.side_effect = RuntimeError("boom")
        mp = MemoryProfiler()
        mp.start()
        mp.stop()
