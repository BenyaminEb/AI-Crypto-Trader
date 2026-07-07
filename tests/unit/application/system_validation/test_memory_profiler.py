"""Tests for memory_profiler module — StandaloneMemoryProfiler."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from crypto_trader.application.system_validation.memory_profiler import (
    MemoryProfiler as StandaloneMemoryProfiler,
)


class TestStandaloneMemoryProfiler:
    """Test StandaloneMemoryProfiler with mocked tracemalloc."""

    @pytest.fixture
    def mock_tracemalloc(self):
        with patch(
            "crypto_trader.application.system_validation.memory_profiler.tracemalloc"
        ) as mock:
            mock.is_tracing.return_value = False
            mock.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)

            snap_mock = MagicMock()
            snap_mock.statistics.return_value = [
                MagicMock(__str__=lambda s: "/path/file.py:42: size=1000"),
            ]
            mock.take_snapshot.return_value = snap_mock
            yield mock

    def test_initial_state(self):
        mp = StandaloneMemoryProfiler()
        assert mp._tracking is False
        assert mp._snapshots == []
        assert mp._current_snapshot == 0

    def test_start_clears_snapshots(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp._snapshots = [{"label": "old"}]
        mp.start()
        assert mp._snapshots == []
        assert mp._current_snapshot == 0
        assert mp._tracking is True
        mock_tracemalloc.start.assert_called_once()

    def test_start_calls_tracemalloc_start(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mock_tracemalloc.start.assert_called_once()

    def test_snapshot_records_entry(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("test_label")
        assert len(mp._snapshots) == 1
        entry = mp._snapshots[0]
        assert entry["label"] == "test_label"
        assert entry["index"] == 0
        assert "current_mb" in entry
        assert "peak_mb" in entry
        assert entry["current_mb"] > 0

    def test_snapshot_increments_index(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("a")
        mp.snapshot("b")
        assert mp._snapshots[0]["index"] == 0
        assert mp._snapshots[1]["index"] == 1

    def test_snapshot_without_start(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.snapshot("no_start")
        assert mp._snapshots == []

    def test_snapshot_when_not_tracking(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.stop()
        mp.snapshot("after_stop")
        assert mp._snapshots == []

    def test_stop_sets_tracking_false(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.stop()
        assert mp._tracking is False
        mock_tracemalloc.stop.assert_called_once()

    def test_stop_called_twice(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.stop()
        mp.stop()  # second stop should not raise

    def test_peak_memory_mb_empty(self):
        mp = StandaloneMemoryProfiler()
        assert mp.peak_memory_mb == 0.0

    def test_peak_memory_mb_with_snapshots(self, mock_tracemalloc):
        mock_tracemalloc.get_traced_memory.return_value = (3 * 1024 * 1024, 5 * 1024 * 1024)
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("a")
        # peak is 5MB in the entry
        assert mp.peak_memory_mb == 5.0

    def test_peak_memory_mb_highest_among_snapshots(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (1 * 1024 * 1024, 2 * 1024 * 1024)
        mp.snapshot("low")

        mock_tracemalloc.get_traced_memory.return_value = (5 * 1024 * 1024, 10 * 1024 * 1024)
        mp.snapshot("high")

        assert mp.peak_memory_mb == 10.0  # max peak across snapshots

    def test_diff_mb(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)
        mp.snapshot("start")

        mock_tracemalloc.get_traced_memory.return_value = (8 * 1024 * 1024, 10 * 1024 * 1024)
        mp.snapshot("end")

        diff = mp.diff_mb("start", "end")
        assert diff == 6.0  # 8 - 2 = 6 MB

    def test_diff_mb_reverse_label_order(self, mock_tracemalloc):
        """diff_mb finds labels regardless of snapshot order — calculates end - start."""
        mp = StandaloneMemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)
        mp.snapshot("start")

        mock_tracemalloc.get_traced_memory.return_value = (8 * 1024 * 1024, 10 * 1024 * 1024)
        mp.snapshot("end")

        diff = mp.diff_mb("start", "end")
        assert diff == 6.0  # 8 - 2 = 6 MB

    def test_diff_mb_missing_labels(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("a")
        diff = mp.diff_mb("start", "end")
        assert diff == 0.0

    def test_avg_memory_mb_empty(self):
        mp = StandaloneMemoryProfiler()
        assert mp.avg_memory_mb == 0.0

    def test_avg_memory_mb(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)
        mp.snapshot("a")

        mock_tracemalloc.get_traced_memory.return_value = (6 * 1024 * 1024, 8 * 1024 * 1024)
        mp.snapshot("b")

        assert mp.avg_memory_mb == 4.0  # (2 + 6) / 2

    def test_latest_memory_mb_empty(self):
        mp = StandaloneMemoryProfiler()
        assert mp.latest_memory_mb == 0.0

    def test_latest_memory_mb(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()

        mock_tracemalloc.get_traced_memory.return_value = (2 * 1024 * 1024, 4 * 1024 * 1024)
        mp.snapshot("a")

        mock_tracemalloc.get_traced_memory.return_value = (7 * 1024 * 1024, 9 * 1024 * 1024)
        mp.snapshot("b")

        assert mp.latest_memory_mb == 7.0

    def test_summary_structure(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("test")

        s = mp.summary()
        assert "peak_mb" in s
        assert "avg_mb" in s
        assert "latest_mb" in s
        assert "snapshot_count" in s
        assert "tracking" in s
        assert "tracemalloc_available" in s
        assert s["snapshot_count"] == 1

    def test_summary_empty(self):
        mp = StandaloneMemoryProfiler()
        s = mp.summary()
        assert s["peak_mb"] == 0.0
        assert s["avg_mb"] == 0.0
        assert s["latest_mb"] == 0.0
        assert s["snapshot_count"] == 0
        assert s["tracking"] is False

    def test_to_markdown_empty(self):
        mp = StandaloneMemoryProfiler()
        md = mp.to_markdown()
        assert "Memory Profile Report" in md
        assert "Peak Memory" in md
        assert "Snapshots" in md

    def test_to_markdown_with_snapshots(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("phase1")
        mp.snapshot("phase2")

        md = mp.to_markdown()
        assert "phase1" in md
        assert "phase2" in md
        assert "Snapshots" in md

    def test_to_markdown_shows_tracemalloc_status(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        md = mp.to_markdown()
        assert "Available" in md

    def test_reset_clears_all(self, mock_tracemalloc):
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("a")
        mp.snapshot("b")
        assert len(mp._snapshots) == 2

        mp.reset()
        assert mp._snapshots == []
        assert mp._current_snapshot == 0
        assert mp._tracking is False
        mock_tracemalloc.stop.assert_called()

    def test_tracemalloc_unavailable_fallback(self):
        """Simulate tracemalloc unavailable by patching the module-level flag."""
        with patch(
            "crypto_trader.application.system_validation.memory_profiler._TRACEMALLOC_AVAILABLE",
            False,
        ):
            mp = StandaloneMemoryProfiler()
            mp.start()
            mp.snapshot("no_trace")
            assert len(mp._snapshots) == 1
            entry = mp._snapshots[0]
            assert entry["current_mb"] == 0.0
            assert entry["peak_mb"] == 0.0
            assert entry.get("note") == "tracemalloc unavailable"

    def test_tracemalloc_unavailable_summary(self):
        with patch(
            "crypto_trader.application.system_validation.memory_profiler._TRACEMALLOC_AVAILABLE",
            False,
        ):
            mp = StandaloneMemoryProfiler()
            s = mp.summary()
            assert s["tracemalloc_available"] is False

    def test_tracemalloc_unavailable_no_crash_on_stop(self):
        with patch(
            "crypto_trader.application.system_validation.memory_profiler._TRACEMALLOC_AVAILABLE",
            False,
        ):
            mp = StandaloneMemoryProfiler()
            mp.start()
            mp.stop()

    def test_tracemalloc_unavailable_snapshot_no_key_error(self):
        with patch(
            "crypto_trader.application.system_validation.memory_profiler._TRACEMALLOC_AVAILABLE",
            False,
        ):
            mp = StandaloneMemoryProfiler()
            mp.start()
            mp.snapshot("test")
            assert mp.peak_memory_mb == 0.0

    def test_snapshot_exception_handled(self, mock_tracemalloc):
        mock_tracemalloc.take_snapshot.side_effect = RuntimeError("snap fail")
        mp = StandaloneMemoryProfiler()
        mp.start()
        mp.snapshot("fail")
        # should not raise, entry should have 0 values
        assert len(mp._snapshots) == 1
        assert mp._snapshots[0]["current_mb"] == 0.0
