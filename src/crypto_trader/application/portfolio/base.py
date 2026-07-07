"""Base portfolio metric protocol and shared DTOs."""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class PortfolioSnapshot:
    """Immutable portfolio state at a point in time."""

    total_equity: Decimal = Decimal("0")
    cash_balance: Decimal = Decimal("0")
    open_position_count: int = 0
    open_positions: tuple[dict[str, Any], ...] = ()
    closed_positions: tuple[dict[str, Any], ...] = ()
    realized_pnl: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    total_pnl: Decimal = Decimal("0")
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_equity": str(self.total_equity),
            "cash_balance": str(self.cash_balance),
            "open_position_count": self.open_position_count,
            "realized_pnl": str(self.realized_pnl),
            "unrealized_pnl": str(self.unrealized_pnl),
            "total_pnl": str(self.total_pnl),
        }


@dataclass(frozen=True)
class PortfolioMetrics:
    """Aggregate portfolio metrics computed by the engine."""

    total_equity: Decimal = Decimal("0")
    cash_balance: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    total_pnl: Decimal = Decimal("0")
    total_commission: Decimal = Decimal("0")
    open_position_count: int = 0
    win_rate: Decimal = Decimal("0")
    profit_factor: Decimal = Decimal("0")
    sharpe_ratio: Decimal = Decimal("0")
    sortino_ratio: Decimal = Decimal("0")
    max_drawdown: Decimal = Decimal("0")
    avg_win: Decimal = Decimal("0")
    avg_loss: Decimal = Decimal("0")
    exposure: Decimal = Decimal("0")
    portfolio_value: Decimal = Decimal("0")
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_equity": str(self.total_equity),
            "cash_balance": str(self.cash_balance),
            "realized_pnl": str(self.realized_pnl),
            "unrealized_pnl": str(self.unrealized_pnl),
            "total_pnl": str(self.total_pnl),
            "total_commission": str(self.total_commission),
            "open_position_count": self.open_position_count,
            "win_rate": str(self.win_rate),
            "profit_factor": str(self.profit_factor),
            "sharpe_ratio": str(self.sharpe_ratio),
            "sortino_ratio": str(self.sortino_ratio),
            "max_drawdown": str(self.max_drawdown),
            "exposure": str(self.exposure),
        }


class BasePortfolioMetric(abc.ABC):
    """Abstract base for portfolio metric plugins.

    Each metric computes ONE aspect of portfolio performance.
    """

    @property
    @abc.abstractmethod
    def name(self) -> str:
        ...

    @abc.abstractmethod
    async def compute(
        self,
        snapshot: PortfolioSnapshot,
        history: tuple[PortfolioSnapshot, ...],
    ) -> Any:
        """Compute a single metric from portfolio state and history."""
        ...

    def __repr__(self) -> str:
        return f"PortfolioMetric({self.name})"
