"""Resource and performance monitors.

Individual monitors for CPU, memory, latency, queue sizes,
and event throughput. Used by SystemDashboardBackend.
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
from typing import Any


# ── Sliding-window helper ────────────────────────────────────────


class _SlidingWindow:
    """Sliding window of (timestamp, value) pairs."""

    __slots__ = ("_data",)

    def __init__(self) -> None:
        self._data: list[tuple[float, float]] = []

    def add(self, value: float) -> None:
        self._data.append((time.monotonic(), value))

    def values(self, window: int | None = None) -> list[float]:
        """Values, optionally limited to the last `window` entries."""
        if window is not None and len(self._data) > window:
            start = len(self._data) - window
            return [v for _, v in self._data[start:]]
        return [v for _, v in self._data]

    def all(self) -> list[tuple[float, float]]:
        return list(self._data)


# ── Monitors ─────────────────────────────────────────────────────


class CPUMonitor:
    """Monitors CPU usage via sampled metrics.

    NOTE: In production, this would read /proc/stat or psutil.
    This version stores externally-provided samples.
    """

    def __init__(self) -> None:
        self._samples: _SlidingWindow = _SlidingWindow()

    def sample(self) -> float:
        """Record and return a CPU usage sample."""
        # Default sample — real implementation uses psutil
        self._samples.add(0.0)
        return 0.0

    def avg(self, window: int = 60) -> float:
        """Average CPU over the last `window` samples."""
        values = self._samples.values(window)
        if not values:
            return 0.0
        return sum(values) / len(values)


class MemoryMonitor:
    """Monitors memory usage via sampled metrics.

    NOTE: In production, this would read /proc/meminfo or psutil.
    """

    def __init__(self) -> None:
        self._samples: _SlidingWindow = _SlidingWindow()
        self._peak: float = 0.0

    def sample(self) -> float:
        """Record and return a memory usage sample (MB)."""
        self._samples.add(0.0)
        return 0.0

    def peak(self) -> float:
        """Highest memory usage recorded."""
        return self._peak


class LatencyMonitor:
    """Tracks latency distributions per named operation."""

    def __init__(self) -> None:
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def record(self, name: str, latency_ms: float) -> None:
        """Record a latency measurement."""
        self._buckets[name].append(latency_ms)

    def avg(self, name: str) -> float:
        """Average latency for a named operation."""
        vals = self._buckets.get(name, [])
        if not vals:
            return 0.0
        return sum(vals) / len(vals)

    def p95(self, name: str) -> float:
        """95th percentile latency."""
        vals = sorted(self._buckets.get(name, []))
        if not vals:
            return 0.0
        idx = math.ceil(len(vals) * 0.95) - 1
        return vals[max(0, idx)]

    def p99(self, name: str) -> float:
        """99th percentile latency."""
        vals = sorted(self._buckets.get(name, []))
        if not vals:
            return 0.0
        idx = math.ceil(len(vals) * 0.99) - 1
        return vals[max(0, idx)]


class QueueMonitor:
    """Tracks queue sizes over time."""

    def __init__(self) -> None:
        self._sizes: dict[str, list[int]] = defaultdict(list)

    def record_size(self, name: str, size: int) -> None:
        """Record a queue size observation."""
        self._sizes[name].append(size)

    def avg_size(self, name: str) -> float:
        """Average queue size."""
        vals = self._sizes.get(name, [])
        if not vals:
            return 0.0
        return sum(vals) / len(vals)

    def peak_size(self, name: str) -> int:
        """Peak queue size."""
        vals = self._sizes.get(name, [])
        return max(vals) if vals else 0


class EventMonitor:
    """Tracks event counts and rates by type."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = defaultdict(int)
        self._timestamps: dict[str, list[float]] = defaultdict(list)

    def record_event(self, event_type: str) -> None:
        """Record an event occurrence."""
        self._counts[event_type] += 1
        self._timestamps[event_type].append(time.monotonic())

    def count(self, event_type: str) -> int:
        """Total count of events of this type."""
        return self._counts.get(event_type, 0)

    def rate(self, event_type: str, window_seconds: float = 60) -> float:
        """Event rate (events/second) within the time window."""
        now = time.monotonic()
        cutoff = now - window_seconds
        recent = [t for t in self._timestamps.get(event_type, []) if t >= cutoff]
        if not recent or window_seconds <= 0:
            return 0.0
        return len(recent) / window_seconds
