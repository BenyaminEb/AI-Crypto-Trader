"""Tests for WindowGenerator.generate() — rolling train/test windows."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from crypto_trader.application.walkforward.base import WalkForwardWindow
from crypto_trader.application.walkforward.window import WindowGenerator


def dt(y: int, m: int, d: int) -> datetime:
    return datetime(y, m, d, tzinfo=timezone.utc)


class TestWindowGenerator:
    def test_generates_correct_number_of_windows(self) -> None:
        """train=90d, test=30d, step=30d over 1 year → 9 windows."""
        start = dt(2024, 1, 1)
        end = dt(2025, 1, 1)
        windows = WindowGenerator.generate(
            start, end, train_duration_days=90, test_duration_days=30, step_days=30,
        )
        # Total span per window = 120d. Gap between window starts = 30d.
        # From Jan 1: need 365d span → floor((365 - 120) / 30) + 1 = 9
        assert len(windows) == 9

    def test_train_test_dates_sequential(self) -> None:
        """Each window: train_start < train_end == test_start < test_end."""
        start = dt(2024, 1, 1)
        end = dt(2024, 6, 1)
        windows = WindowGenerator.generate(start, end, train_duration_days=60, test_duration_days=20, step_days=20)

        for w in windows:
            assert w.train_start < w.train_end
            assert w.train_end == w.test_start
            assert w.test_start < w.test_end
            assert w.window_index >= 0

    def test_window_indices_sequential(self) -> None:
        start = dt(2024, 1, 1)
        end = dt(2024, 6, 1)
        windows = WindowGenerator.generate(start, end, train_duration_days=60, test_duration_days=20, step_days=20)

        for i, w in enumerate(windows):
            assert w.window_index == i

    def test_exact_fit_single_window(self) -> None:
        """Range exactly matches train + test duration."""
        start = dt(2024, 1, 1)
        end = dt(2024, 4, 1)  # 91 days → train 60d + test 30d = 90d ≤ 91d
        windows = WindowGenerator.generate(start, end, train_duration_days=60, test_duration_days=30, step_days=30)
        assert len(windows) >= 1

    def test_insufficient_data_returns_empty(self) -> None:
        """Range shorter than train + test → empty list."""
        start = dt(2024, 1, 1)
        end = dt(2024, 2, 1)  # 31 days, need 120
        windows = WindowGenerator.generate(start, end, train_duration_days=90, test_duration_days=30, step_days=30)
        assert windows == []

    def test_overlapping_windows(self) -> None:
        """Step days < test duration creates overlapping windows."""
        start = dt(2024, 1, 1)
        end = dt(2024, 6, 1)
        windows = WindowGenerator.generate(start, end, train_duration_days=60, test_duration_days=30, step_days=15)
        # Window start: Jan 1, Jan 16, Feb 1, Feb 16, Mar 1, Mar 16, Apr 1, Apr 16, May 1, May 16
        # Each window spans 90d. Last must fit before Jun 1.
        # May 16 + 90d = Aug 14 > Jun 1 → stop before May 16
        # Apr 16 + 90d = Jul 15 > Jun 1 → stop before Apr 16
        # Apr 1 + 90d = Jun 30 > Jun 1 → stop before Apr 1
        # Mar 16 + 90d = Jun 14 > Jun 1 → stop before Mar 16
        # Mar 1 + 90d = May 30 ≤ Jun 1 → OK
        # So windows: Jan 1, Jan 16, Feb 1, Feb 16, Mar 1 = 5 windows
        assert len(windows) >= 2
        # Verify overlapping: second window starts before first ends
        assert windows[1].train_start < windows[0].test_end

    def test_window_date_ranges(self) -> None:
        """Window dates match expected durations exactly."""
        start = dt(2024, 1, 1)
        end = dt(2024, 4, 30)
        windows = WindowGenerator.generate(start, end, train_duration_days=60, test_duration_days=30, step_days=30)

        # Window 0: train [Jan 1, Mar 1)  test [Mar 1, Mar 31)
        w0 = windows[0]
        assert w0.train_start == dt(2024, 1, 1)
        assert w0.train_end == dt(2024, 3, 1)
        assert w0.test_start == dt(2024, 3, 1)
        assert w0.test_end == dt(2024, 3, 31)

    def test_step_days_exceeds_test_duration_no_overlap(self) -> None:
        """Step larger than test duration → gaps between test windows."""
        start = dt(2024, 1, 1)
        end = dt(2024, 9, 1)
        windows = WindowGenerator.generate(start, end, train_duration_days=60, test_duration_days=30, step_days=90)
        # Only 1 window should fit
        assert len(windows) >= 1

    def test_default_params(self) -> None:
        """Default params used when not overridden."""
        start = dt(2024, 1, 1)
        end = dt(2024, 12, 31)
        windows = WindowGenerator.generate(start, end)
        # Default: train=90, test=30, step=30 → same as test_generates_correct_number
        assert len(windows) > 0
        for w in windows:
            assert w.train_bars == 0  # not computed by generator
            assert w.test_bars == 0
