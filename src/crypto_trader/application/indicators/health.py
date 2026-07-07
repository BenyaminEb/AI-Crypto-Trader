"""Indicator health tracking.

Tracks calculation counts, errors, and latency per indicator.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class IndicatorStats:
    """Per-indicator execution statistics."""

    name: str
    call_count: int = 0
    error_count: int = 0
    total_time_ms: float = 0.0
    last_error: str | None = None
    last_called_at: datetime | None = None
    last_error_at: datetime | None = None

    @property
    def avg_time_ms(self) -> float:
        if self.call_count == 0:
            return 0.0
        return self.total_time_ms / self.call_count

    @property
    def error_rate(self) -> float:
        total = self.call_count + self.error_count
        if total == 0:
            return 0.0
        return self.error_count / total

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "call_count": self.call_count,
            "error_count": self.error_count,
            "avg_time_ms": round(self.avg_time_ms, 3),
            "error_rate": round(self.error_rate, 4),
            "last_error": self.last_error,
        }


class IndicatorHealth:
    """Aggregate health tracking for all indicators."""

    def __init__(self) -> None:
        self._stats: dict[str, IndicatorStats] = {}

    def get_stats(self, name: str) -> IndicatorStats:
        """Get or create stats for an indicator."""
        if name not in self._stats:
            self._stats[name] = IndicatorStats(name=name)
        return self._stats[name]

    def record_success(self, name: str, elapsed_ms: float) -> None:
        stats = self.get_stats(name)
        stats.call_count += 1
        stats.total_time_ms += elapsed_ms
        stats.last_called_at = datetime.now(timezone.utc)

    def record_error(self, name: str, error: str) -> None:
        stats = self.get_stats(name)
        stats.error_count += 1
        stats.last_error = error
        stats.last_error_at = datetime.now(timezone.utc)

    def all_stats(self) -> list[IndicatorStats]:
        return list(self._stats.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "indicators": [s.to_dict() for s in self._stats.values()],
            "total_indicators": len(self._stats),
        }

    def reset(self) -> None:
        self._stats.clear()
