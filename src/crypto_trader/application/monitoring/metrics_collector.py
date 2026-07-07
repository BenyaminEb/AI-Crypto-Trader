"""Metrics collector — time-series data points.

Stores (timestamp, value) pairs keyed by metric name.
Supports avg, p95, p99 within a sliding time window.
"""
from __future__ import annotations

import bisect
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


class MetricsCollector:
    """Collects time-series metric data points.

    Each metric is a list of (datetime, float) pairs in chronological order.
    """

    def __init__(self) -> None:
        self._metrics: dict[str, list[tuple[datetime, float]]] = defaultdict(
            list
        )

    def record(
        self, name: str, value: float, tags: dict[str, Any] | None = None
    ) -> None:
        """Record a metric data point."""
        _ = tags  # reserved for future use
        now = datetime.now(timezone.utc)
        self._metrics[name].append((now, value))

    def get_metric(
        self, name: str
    ) -> list[tuple[datetime, float]]:
        """Get all data points for a metric."""
        return list(self._metrics.get(name, []))

    def avg(self, name: str, window_seconds: float = 300) -> float:
        """Average of values within the last window_seconds."""
        points = self._window(name, window_seconds)
        if not points:
            return 0.0
        return sum(v for _, v in points) / len(points)

    def p95(self, name: str, window_seconds: float = 300) -> float:
        """95th percentile within the last window_seconds."""
        points = self._window(name, window_seconds)
        return _percentile([v for _, v in points], 95)

    def p99(self, name: str, window_seconds: float = 300) -> float:
        """99th percentile within the last window_seconds."""
        points = self._window(name, window_seconds)
        return _percentile([v for _, v in points], 99)

    def reset(self) -> None:
        """Clear all collected metrics."""
        self._metrics.clear()

    def _window(
        self, name: str, window_seconds: float
    ) -> list[tuple[datetime, float]]:
        """Return data points within the sliding window."""
        points = self._metrics.get(name, [])
        if not points:
            return []
        cutoff = datetime.now(timezone.utc).timestamp() - window_seconds
        # Points are chronological — binary search for the start
        timestamps = [p[0].timestamp() for p in points]
        start = bisect.bisect_left(timestamps, cutoff)
        return points[start:]


def _percentile(values: list[float], p: int) -> float:
    """Compute the p-th percentile."""
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    k = (len(sorted_vals) - 1) * p / 100.0
    f = int(k)
    c = f + 1
    if c >= len(sorted_vals):
        return sorted_vals[-1]
    return sorted_vals[f] + (k - f) * (sorted_vals[c] - sorted_vals[f])
