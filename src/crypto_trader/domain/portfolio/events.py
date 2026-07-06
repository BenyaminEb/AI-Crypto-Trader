"""Portfolio domain events.

Events emitted when portfolio state changes occur.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.common.base import DomainEvent


class BalanceUpdated(DomainEvent):
    """Emitted when an asset balance changes."""

    def __init__(
        self,
        portfolio_id: str,
        asset: str,
        free: Decimal,
        locked: Decimal,
        total: Decimal,
        usd_value: Decimal,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.portfolio_id = portfolio_id
        self.asset = asset
        self.free = free
        self.locked = locked
        self.total = total
        self.usd_value = usd_value


class PortfolioRebalanced(DomainEvent):
    """Emitted when the portfolio is rebalanced."""

    def __init__(
        self,
        portfolio_id: str,
        changes: list[dict[str, Any]],
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.portfolio_id = portfolio_id
        self.changes = changes


class RiskThresholdBreached(DomainEvent):
    """Emitted when a risk threshold is exceeded."""

    def __init__(
        self,
        portfolio_id: str,
        metric: str,
        threshold: Decimal,
        current_value: Decimal,
        severity: str = "WARNING",
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.portfolio_id = portfolio_id
        self.metric = metric
        self.threshold = threshold
        self.current_value = current_value
        self.severity = severity


class DailyPnLCalculated(DomainEvent):
    """Emitted when daily P&L is calculated."""

    def __init__(
        self,
        portfolio_id: str,
        date: str,
        daily_pnl: Decimal,
        total_pnl: Decimal,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.portfolio_id = portfolio_id
        self.date = date
        self.daily_pnl = daily_pnl
        self.total_pnl = total_pnl
