"""LatencyProfiler — measures operation latency with percentiles.

Records avg, p95, p99 for each operation type.
Uses time.monotonic() per spec.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Callable


class LatencyProfiler:
    """Measures latency of every engine operation.

    Records avg, p95, p99 for each operation type.
    Thread-safe for single-thread usage.
    """

    def __init__(self) -> None:
        self._latencies: dict[str, list[float]] = {}

    async def profile(self, name: str, fn: Callable, *args: Any, **kwargs: Any) -> Any:
        """Execute fn and record its latency in ms."""
        start = time.monotonic()
        if asyncio.iscoroutinefunction(fn):
            result = await fn(*args, **kwargs)
        else:
            result = fn(*args, **kwargs)
        elapsed = (time.monotonic() - start) * 1000  # ms
        self._latencies.setdefault(name, []).append(elapsed)
        return result

    def avg(self, name: str) -> float:
        """Average latency in ms for named operation."""
        samples = self._latencies.get(name, [])
        if not samples:
            return 0.0
        return sum(samples) / len(samples)

    def p95(self, name: str) -> float:
        """P95 latency in ms for named operation."""
        samples = self._latencies.get(name, [])
        if not samples:
            return 0.0
        sorted_s = sorted(samples)
        idx = int(len(sorted_s) * 0.95)
        return sorted_s[min(idx, len(sorted_s) - 1)]

    def p99(self, name: str) -> float:
        """P99 latency in ms for named operation."""
        samples = self._latencies.get(name, [])
        if not samples:
            return 0.0
        sorted_s = sorted(samples)
        idx = int(len(sorted_s) * 0.99)
        return sorted_s[min(idx, len(sorted_s) - 1)]

    def min_ms(self, name: str) -> float:
        """Minimum latency in ms for named operation."""
        samples = self._latencies.get(name, [])
        return min(samples) if samples else 0.0

    def max_ms(self, name: str) -> float:
        """Maximum latency in ms for named operation."""
        samples = self._latencies.get(name, [])
        return max(samples) if samples else 0.0

    def count(self, name: str) -> int:
        """Number of samples for named operation."""
        return len(self._latencies.get(name, []))

    def summary(self) -> dict[str, dict[str, float]]:
        """Return {operation: {avg, p95, p99, min, max, count}}."""
        result: dict[str, dict[str, float]] = {}
        for name, samples in self._latencies.items():
            sorted_s = sorted(samples)
            p95_idx = int(len(sorted_s) * 0.95)
            p99_idx = int(len(sorted_s) * 0.99)
            result[name] = {
                "avg_ms": round(sum(samples) / len(samples), 3),
                "p50_ms": round(sorted_s[len(sorted_s) // 2], 3),
                "p95_ms": round(sorted_s[min(p95_idx, len(sorted_s) - 1)], 3),
                "p99_ms": round(sorted_s[min(p99_idx, len(sorted_s) - 1)], 3),
                "min_ms": round(sorted_s[0], 3),
                "max_ms": round(sorted_s[-1], 3),
                "count": len(samples),
            }
        return result

    def to_markdown(self) -> str:
        """Generate markdown latency report."""
        summary = self.summary()
        if not summary:
            return "# Latency Report\n\nNo data recorded."

        lines: list[str] = []
        lines.append("# Latency Report")
        lines.append("")
        lines.append("| Operation | Count | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | Min (ms) | Max (ms) |")
        lines.append("|-----------|-------|----------|----------|----------|----------|----------|----------|")
        for name, stats in sorted(summary.items()):
            lines.append(
                f"| {name} | {stats['count']} | {stats['avg_ms']:.3f} | "
                f"{stats['p50_ms']:.3f} | {stats['p95_ms']:.3f} | "
                f"{stats['p99_ms']:.3f} | {stats['min_ms']:.3f} | {stats['max_ms']:.3f} |"
            )
        lines.append("")
        return "\n".join(lines)

    def reset(self) -> None:
        """Clear all recorded latencies."""
        self._latencies.clear()
