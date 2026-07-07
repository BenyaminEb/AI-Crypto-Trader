"""Health tracking for the Persistence Layer.

Tracks health of Redis and PostgreSQL connections,
operation counts, and failure counts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class BackendHealth:
    """Health state for a single persistence backend."""

    connected: bool = False
    last_check: datetime | None = None
    total_ops: int = 0
    failed_ops: int = 0

    @property
    def uptime_ratio(self) -> float:
        """Fraction of operations that succeeded."""
        if self.total_ops == 0:
            return 1.0
        return 1.0 - (self.failed_ops / self.total_ops)


@dataclass
class PersistenceHealth:
    """Aggregate health for the entire Persistence Layer.

    Both Redis and PostgreSQL health are tracked independently
    since the layer must tolerate partial failures.
    """

    redis: BackendHealth = field(default_factory=BackendHealth)
    postgres: BackendHealth = field(default_factory=BackendHealth)
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    worker_active: bool = False
    last_event_at: datetime | None = None
    total_events_received: int = 0

    def record_redis_success(self) -> None:
        """Record a successful Redis operation."""
        self.redis.total_ops += 1
        self.redis.connected = True
        self.redis.last_check = datetime.now(timezone.utc)

    def record_redis_failure(self) -> None:
        """Record a failed Redis operation."""
        self.redis.total_ops += 1
        self.redis.failed_ops += 1
        self.redis.connected = False
        self.redis.last_check = datetime.now(timezone.utc)

    def record_postgres_success(self) -> None:
        """Record a successful PostgreSQL operation."""
        self.postgres.total_ops += 1
        self.postgres.connected = True
        self.postgres.last_check = datetime.now(timezone.utc)

    def record_postgres_failure(self) -> None:
        """Record a failed PostgreSQL operation."""
        self.postgres.total_ops += 1
        self.postgres.failed_ops += 1
        self.postgres.connected = False
        self.postgres.last_check = datetime.now(timezone.utc)

    def record_event_received(self) -> None:
        """Record that a bus event was received."""
        self.total_events_received += 1
        self.last_event_at = datetime.now(timezone.utc)

    @property
    def healthy(self) -> bool:
        """Overall health: at least one backend is connected."""
        return self.redis.connected or self.postgres.connected

    def to_dict(self) -> dict[str, Any]:
        """Serialize health state for diagnostics."""
        return {
            "redis": {
                "connected": self.redis.connected,
                "total_ops": self.redis.total_ops,
                "failed_ops": self.redis.failed_ops,
                "uptime_ratio": round(self.redis.uptime_ratio, 4),
            },
            "postgres": {
                "connected": self.postgres.connected,
                "total_ops": self.postgres.total_ops,
                "failed_ops": self.postgres.failed_ops,
                "uptime_ratio": round(self.postgres.uptime_ratio, 4),
            },
            "worker_active": self.worker_active,
            "total_events_received": self.total_events_received,
            "healthy": self.healthy,
        }
