"""Runtime performance monitor — CPU, RAM, latency tracking.

Saves metrics every minute to runtime_output/metrics/.
"""
from __future__ import annotations

import csv
import os
import time
from pathlib import Path
from typing import Any


class RuntimeMonitor:
    """Tracks CPU, RAM, latency, throughput during runtime."""

    def __init__(self, metrics_dir: Path) -> None:
        self._metrics_dir = metrics_dir
        self._metrics_dir.mkdir(parents=True, exist_ok=True)
        self._samples: list[dict[str, Any]] = []
        self._start = time.monotonic()

    def sample(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        """Take a performance sample."""
        import psutil

        proc = psutil.Process()
        mem = proc.memory_info()

        sample = {
            "elapsed_seconds": time.monotonic() - self._start,
            "cpu_percent": proc.cpu_percent(interval=0),
            "memory_mb": mem.rss / (1024 * 1024),
        }
        if extra:
            sample.update(extra)

        self._samples.append(sample)
        return sample

    def save_csv(self) -> None:
        """Write all samples to metrics.csv."""
        if not self._samples:
            return
        path = self._metrics_dir / "performance.csv"
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=self._samples[0].keys())
            w.writeheader()
            w.writerows(self._samples)

    @property
    def samples(self) -> list[dict[str, Any]]:
        return list(self._samples)

    def summary(self) -> dict[str, Any]:
        """Aggregate performance summary."""
        if not self._samples:
            return {}
        cpus = [s.get("cpu_percent", 0) for s in self._samples]
        mems = [s.get("memory_mb", 0) for s in self._samples]
        return {
            "avg_cpu_pct": sum(cpus) / len(cpus),
            "peak_cpu_pct": max(cpus),
            "peak_memory_mb": max(mems),
            "final_memory_mb": mems[-1] if mems else 0,
            "samples": len(self._samples),
        }
