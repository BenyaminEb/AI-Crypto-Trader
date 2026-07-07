"""Performance metrics collectors.

Latency profiler (P50/P95/P99).
Memory profiler (peak/avg/max).
Throughput counter (events/sec).
"""
from __future__ import annotations

import gc
import time
import tracemalloc
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from statistics import median
from typing import Any


@dataclass
class PerformanceMetrics:
    """Aggregate performance measurements."""

    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    peak_ram_mb: float = 0.0
    avg_ram_mb: float = 0.0
    peak_cpu_percent: float = 0.0
    avg_cpu_percent: float = 0.0
    events_per_sec: float = 0.0
    items_per_sec: float = 0.0
    total_duration_sec: float = 0.0
    total_items: int = 0
    sample_count: int = 0
    dimensions: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "avg_latency_ms": round(self.avg_latency_ms, 3),
            "p50_latency_ms": round(self.p50_latency_ms, 3),
            "p95_latency_ms": round(self.p95_latency_ms, 3),
            "p99_latency_ms": round(self.p99_latency_ms, 3),
            "peak_ram_mb": round(self.peak_ram_mb, 2),
            "avg_ram_mb": round(self.avg_ram_mb, 2),
            "peak_cpu_percent": round(self.peak_cpu_percent, 2),
            "avg_cpu_percent": round(self.avg_cpu_percent, 2),
            "events_per_sec": round(self.events_per_sec, 2),
            "items_per_sec": round(self.items_per_sec, 2),
            "total_duration_sec": round(self.total_duration_sec, 3),
            "total_items": self.total_items,
        }


class LatencyProfiler:
    """Measures operation latency with percentile stats."""

    def __init__(self, name: str = "default") -> None:
        self._name = name
        self._samples: list[float] = []
        self._timers: dict[str, float] = {}
        self._labels: dict[str, list[float]] = defaultdict(list)

    def start(self, label: str = "measure") -> None:
        self._timers[label] = time.monotonic()

    def stop(self, label: str = "measure") -> float:
        elapsed = (time.monotonic() - self._timers.get(label, 0.0)) * 1000  # ms
        self._samples.append(elapsed)
        self._labels[label].append(elapsed)
        return elapsed

    @property
    def samples(self) -> list[float]:
        return list(self._samples)

    @property
    def count(self) -> int:
        return len(self._samples)

    def avg_ms(self) -> float:
        if not self._samples:
            return 0.0
        return sum(self._samples) / len(self._samples)

    def p50_ms(self) -> float:
        if not self._samples:
            return 0.0
        return median(self._samples)

    def p95_ms(self) -> float:
        if not self._samples:
            return 0.0
        sorted_s = sorted(self._samples)
        idx = int(len(sorted_s) * 0.95)
        return sorted_s[min(idx, len(sorted_s) - 1)]

    def p99_ms(self) -> float:
        if not self._samples:
            return 0.0
        sorted_s = sorted(self._samples)
        idx = int(len(sorted_s) * 0.99)
        return sorted_s[min(idx, len(sorted_s) - 1)]

    def max_ms(self) -> float:
        return max(self._samples) if self._samples else 0.0

    def min_ms(self) -> float:
        return min(self._samples) if self._samples else 0.0

    def by_label(self) -> dict[str, list[float]]:
        return dict(self._labels)

    def reset(self) -> None:
        self._samples.clear()
        self._timers.clear()
        self._labels.clear()

    def to_metrics(self) -> PerformanceMetrics:
        return PerformanceMetrics(
            avg_latency_ms=self.avg_ms(),
            p50_latency_ms=self.p50_ms(),
            p95_latency_ms=self.p95_ms(),
            p99_latency_ms=self.p99_ms(),
            sample_count=self.count,
        )


class MemoryProfiler:
    """Tracks memory usage during operation."""

    def __init__(self) -> None:
        self._snapshots: list[tracemalloc.Snapshot] = []
        self._peak_size: int = 0
        self._total_size: int = 0
        self._count: int = 0
        self._tracking: bool = False

    def start(self) -> None:
        gc.collect()
        tracemalloc.start()
        self._snapshots = []
        self._peak_size = 0
        self._total_size = 0
        self._count = 0
        self._tracking = True

    def snapshot(self) -> None:
        """Take a memory snapshot."""
        if not self._tracking:
            return
        try:
            snap = tracemalloc.take_snapshot()
            self._snapshots.append(snap)
            current, peak = tracemalloc.get_traced_memory()
            if current > self._peak_size:
                self._peak_size = current
            self._total_size += current
            self._count += 1
        except Exception:
            pass

    def stop(self) -> None:
        self._tracking = False
        try:
            tracemalloc.stop()
        except Exception:
            pass

    @property
    def peak_mb(self) -> float:
        return self._peak_size / (1024 * 1024)

    @property
    def avg_mb(self) -> float:
        if self._count == 0:
            return 0.0
        avg_bytes = self._total_size / self._count if self._count > 0 else 0
        return avg_bytes / (1024 * 1024)

    @property
    def current_mb(self) -> float:
        return tracemalloc.get_traced_memory()[0] / (1024 * 1024)

    def top_stats(self, n: int = 10) -> list[str]:
        """Return top N memory allocations by size."""
        if not self._snapshots:
            return []
        latest = self._snapshots[-1]
        stats = latest.statistics("lineno")
        return [str(s) for s in stats[:n]]

    def reset(self) -> None:
        self.stop()
        self._snapshots.clear()
        self._peak_size = 0
        self._total_size = 0
        self._count = 0
