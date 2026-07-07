"""MarketDataHealth — health tracking for market data backends.

Reports Redis and PostgreSQL connectivity status
from the Market Data Service perspective.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class MarketDataHealth:
    """Health state of market data backends.

    Reports whether Redis and PostgreSQL are reachable
    and serving market data.
    """

    redis_connected: bool = True
    postgres_connected: bool = True
    last_check: datetime | None = None

    def mark_redis_down(self) -> None:
        self.redis_connected = False
        self.last_check = datetime.now(timezone.utc)

    def mark_redis_up(self) -> None:
        self.redis_connected = True
        self.last_check = datetime.now(timezone.utc)

    def mark_postgres_down(self) -> None:
        self.postgres_connected = False
        self.last_check = datetime.now(timezone.utc)

    def mark_postgres_up(self) -> None:
        self.postgres_connected = True
        self.last_check = datetime.now(timezone.utc)

    @property
    def healthy(self) -> bool:
        """At least one backend is available for reads."""
        return self.redis_connected or self.postgres_connected

    def to_dict(self) -> dict[str, Any]:
        return {
            "redis_connected": self.redis_connected,
            "postgres_connected": self.postgres_connected,
            "healthy": self.healthy,
            "last_check": self.last_check.isoformat() if self.last_check else None,
        }
