"""MemoryProfiler — tracks memory usage of engine operations.

Takes snapshots with tracemalloc. Handles ImportError gracefully
(no-op when tracemalloc unavailable).
"""
from __future__ import annotations

import gc
from typing import Any

try:
    import tracemalloc

    _TRACEMALLOC_AVAILABLE = True
except ImportError:
    _TRACEMALLOC_AVAILABLE = False


class MemoryProfiler:
    """Tracks memory usage of engine operations.

    Uses tracemalloc for precise allocation tracking.
    Graceful no-op when tracemalloc not available.
    """

    def __init__(self) -> None:
        self._snapshots: list[dict[str, Any]] = []
        self._tracking: bool = False
        self._current_snapshot: int = 0

        if _TRACEMALLOC_AVAILABLE:
            self._tracemalloc_snapshots: list[Any] = []
            self._peak_size: int = 0
            self._total_size: int = 0
        else:
            self._tracemalloc_snapshots = []
            self._peak_size = 0
            self._total_size = 0

    def start(self) -> None:
        """Start memory tracking."""
        gc.collect()
        self._snapshots.clear()
        self._current_snapshot = 0
        self._tracking = True

        if _TRACEMALLOC_AVAILABLE:
            self._tracemalloc_snapshots.clear()
            self._peak_size = 0
            self._total_size = 0
            tracemalloc.start()

    def snapshot(self, label: str = "") -> None:
        """Record current memory usage with label.

        Handles ImportError gracefully — no-op when tracemalloc
        not available.
        """
        if not self._tracking:
            return

        entry: dict[str, Any] = {"label": label, "index": self._current_snapshot}
        self._current_snapshot += 1

        if _TRACEMALLOC_AVAILABLE:
            try:
                snap = tracemalloc.take_snapshot()
                self._tracemalloc_snapshots.append(snap)
                current, peak = tracemalloc.get_traced_memory()
                entry["current_bytes"] = current
                entry["peak_bytes"] = peak
                entry["current_mb"] = round(current / (1024 * 1024), 3)
                entry["peak_mb"] = round(peak / (1024 * 1024), 3)

                if current > self._peak_size:
                    self._peak_size = current
                self._total_size += current
            except Exception:
                entry["current_mb"] = 0.0
                entry["peak_mb"] = 0.0
        else:
            entry["current_mb"] = 0.0
            entry["peak_mb"] = 0.0
            entry["note"] = "tracemalloc unavailable"

        self._snapshots.append(entry)

    def stop(self) -> None:
        """Stop memory tracking."""
        self._tracking = False
        if _TRACEMALLOC_AVAILABLE:
            try:
                tracemalloc.stop()
            except Exception:
                pass

    @property
    def peak_memory_mb(self) -> float:
        """Peak memory in MB across all snapshots."""
        if not self._snapshots:
            return 0.0
        return max(s.get("peak_mb", 0.0) for s in self._snapshots)

    def diff_mb(self, start_label: str, end_label: str) -> float:
        """Memory difference between two labeled snapshots in MB."""
        start_mb: float = 0.0
        end_mb: float = 0.0
        for s in self._snapshots:
            if s["label"] == start_label:
                start_mb = s.get("current_mb", 0.0)
            if s["label"] == end_label:
                end_mb = s.get("current_mb", 0.0)
        return round(end_mb - start_mb, 3)

    @property
    def avg_memory_mb(self) -> float:
        """Average memory in MB across all snapshots."""
        if not self._snapshots:
            return 0.0
        total = sum(s.get("current_mb", 0.0) for s in self._snapshots)
        return round(total / len(self._snapshots), 3)

    @property
    def latest_memory_mb(self) -> float:
        """Most recent snapshot memory in MB."""
        if not self._snapshots:
            return 0.0
        return self._snapshots[-1].get("current_mb", 0.0)

    def summary(self) -> dict[str, Any]:
        """Return memory summary."""
        return {
            "peak_mb": self.peak_memory_mb,
            "avg_mb": self.avg_memory_mb,
            "latest_mb": self.latest_memory_mb,
            "snapshot_count": len(self._snapshots),
            "tracking": self._tracking,
            "tracemalloc_available": _TRACEMALLOC_AVAILABLE,
        }

    def to_markdown(self) -> str:
        """Generate markdown memory report."""
        summary = self.summary()
        lines: list[str] = []
        lines.append("# Memory Profile Report")
        lines.append("")
        lines.append(f"- **Peak Memory:** {summary['peak_mb']:.3f} MB")
        lines.append(f"- **Average Memory:** {summary['avg_mb']:.3f} MB")
        lines.append(f"- **Latest Memory:** {summary['latest_mb']:.3f} MB")
        lines.append(f"- **Snapshots:** {summary['snapshot_count']}")
        lines.append(f"- **Tracemalloc:** {'Available' if summary['tracemalloc_available'] else 'Unavailable'}")
        lines.append("")

        if self._snapshots:
            lines.append("### Snapshots")
            lines.append("| # | Label | Current (MB) | Peak (MB) |")
            lines.append("|---|-------|-------------|-----------|")
            for s in self._snapshots:
                lines.append(
                    f"| {s['index']} | {s['label']} | "
                    f"{s.get('current_mb', 0):.3f} | "
                    f"{s.get('peak_mb', 0):.3f} |"
                )
            lines.append("")

        return "\n".join(lines)

    def reset(self) -> None:
        """Clear all snapshots and stop tracking."""
        self.stop()
        self._snapshots.clear()
        self._current_snapshot = 0
