"""Execution metrics — latency tracking, fill volume, percentiles.

Collects order execution latencies and fill volumes for
monitoring and performance analysis.
"""

from __future__ import annotations

import math
from collections import deque
from decimal import Decimal
from typing import Any


class ExecutionMetrics:
    """Tracks execution performance metrics.

    Maintains sliding windows for latency and cumulative
    counters for fill volume.
    """

    def __init__(self, max_samples: int = 10_000) -> None:
        self._latencies: deque[float] = deque(maxlen=max_samples)
        self._fills: deque[Decimal] = deque(maxlen=max_samples)
        self._total_fill_volume: Decimal = Decimal("0")

    def record_order_latency(self, latency_ms: float) -> None:
        """Record a single order execution latency in ms."""
        self._latencies.append(latency_ms)

    def record_fill(self, quantity: Decimal) -> None:
        """Record a fill quantity."""
        self._fills.append(quantity)
        self._total_fill_volume += quantity

    def avg_order_latency(self) -> float:
        """Mean latency across all recorded samples."""
        if not self._latencies:
            return 0.0
        return sum(self._latencies) / len(self._latencies)

    def p95_order_latency(self) -> float:
        """95th percentile latency."""
        return self._percentile(self._latencies, 95)

    def p99_order_latency(self) -> float:
        """99th percentile latency."""
        return self._percentile(self._latencies, 99)

    def total_fill_volume(self) -> Decimal:
        """Cumulative fill volume."""
        return self._total_fill_volume

    def summary(self) -> dict[str, Any]:
        """Return a snapshot of all metrics."""
        return {
            "avg_latency_ms": self.avg_order_latency(),
            "p95_latency_ms": self.p95_order_latency(),
            "p99_latency_ms": self.p99_order_latency(),
            "total_fill_volume": str(self.total_fill_volume()),
            "fill_count": len(self._fills),
            "latency_samples": len(self._latencies),
        }

    def reset(self) -> None:
        """Clear all recorded data."""
        self._latencies.clear()
        self._fills.clear()
        self._total_fill_volume = Decimal("0")

    @staticmethod
    def _percentile(data: deque[float], p: int) -> float:
        """Compute the p-th percentile of a sorted sample."""
        if not data:
            return 0.0
        sorted_data = sorted(data)
        k = (p / 100.0) * (len(sorted_data) - 1)
        f = math.floor(k)
        c = math.ceil(k)
        if f == c:
            return sorted_data[int(k)]
        return sorted_data[f] * (c - k) + sorted_data[c] * (k - f)
