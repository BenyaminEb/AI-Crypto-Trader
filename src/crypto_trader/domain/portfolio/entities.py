"""Portfolio domain entities and aggregates.

Tracks portfolio composition, balances, risk metrics,
and financial performance.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.domain.common.base import AggregateRoot, EntityId
from crypto_trader.domain.portfolio.value_objects import (
    Allocation,
    AllocationType,
    Currency,
    Money,
    RiskTier,
)


class PortfolioId(EntityId):
    """Identifier for a portfolio."""
    pass


@dataclass
class Balance:
    """Asset balance snapshot at a point in time."""

    asset: str
    free: Decimal
    locked: Decimal
    total: Decimal
    usd_value: Decimal = Decimal("0")
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def available(self) -> Decimal:
        return self.free

    @property
    def in_use(self) -> Decimal:
        return self.locked


@dataclass
class AssetHolding:
    """An asset holding within a portfolio."""

    symbol: str
    quantity: Decimal
    avg_entry_price: Decimal
    current_price: Decimal
    cost_basis: Decimal
    market_value: Decimal

    @property
    def unrealized_pnl(self) -> Decimal:
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_percent(self) -> Decimal:
        if self.cost_basis == Decimal("0"):
            return Decimal("0")
        return (self.unrealized_pnl / self.cost_basis) * Decimal("100")


@dataclass
class RiskProfile:
    """Risk assessment for a portfolio."""

    max_drawdown: Decimal = Decimal("0")
    volatility_24h: Decimal = Decimal("0")
    sharpe_ratio: Decimal = Decimal("0")
    var_95: Decimal = Decimal("0")  # Value at Risk (95%)
    exposure_percent: Decimal = Decimal("0")
    leverage_used: Decimal = Decimal("1")
    margin_usage_percent: Decimal = Decimal("0")
    risk_tier: RiskTier = RiskTier.MODERATE


@dataclass
class PnLSummary:
    """Profit and loss summary."""

    total_pnl: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    daily_pnl: Decimal = Decimal("0")
    weekly_pnl: Decimal = Decimal("0")
    monthly_pnl: Decimal = Decimal("0")
    total_returns_percent: Decimal = Decimal("0")
    winning_days: int = 0
    losing_days: int = 0
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def win_rate(self) -> float:
        total = self.winning_days + self.losing_days
        if total == 0:
            return 0.0
        return (self.winning_days / total) * 100.0


class Portfolio(AggregateRoot):
    """A trading portfolio (aggregate root).

    Tracks all balances, positions, and performance metrics
    for a collection of trading activities.
    """

    __slots__ = (
        "_id",
        "_name",
        "_owner_id",
        "_total_equity",
        "_free_collateral",
        "_total_margin_used",
        "_balances",
        "_allocations",
        "_allocation_type",
        "_risk_profile",
        "_pnl_summary",
        "_is_active",
        "_created_at",
        "_updated_at",
    )

    def __init__(
        self,
        name: str,
        owner_id: str,
        allocation_type: AllocationType = AllocationType.EQUAL_WEIGHT,
        risk_tier: RiskTier = RiskTier.MODERATE,
        portfolio_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = PortfolioId(portfolio_id)
        self._name = name
        self._owner_id = owner_id
        self._total_equity = Decimal("0")
        self._free_collateral = Decimal("0")
        self._total_margin_used = Decimal("0")
        self._balances: dict[str, Balance] = {}
        self._allocations: list[Allocation] = []
        self._allocation_type = allocation_type
        self._risk_profile = RiskProfile(risk_tier=risk_tier)
        self._pnl_summary = PnLSummary()
        self._is_active = True
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    @property
    def id(self) -> PortfolioId:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def total_equity(self) -> Decimal:
        return self._total_equity

    @property
    def free_collateral(self) -> Decimal:
        return self._free_collateral

    @property
    def balances(self) -> dict[str, Balance]:
        return dict(self._balances)

    @property
    def risk_profile(self) -> RiskProfile:
        return self._risk_profile

    @property
    def pnl_summary(self) -> PnLSummary:
        return self._pnl_summary

    def update_balance(self, balance: Balance) -> None:
        """Update balance for a specific asset."""
        self._balances[balance.asset] = balance
        self._recalculate_equity()
        self._updated_at = datetime.now(timezone.utc)

    def update_balances(self, balances: list[Balance]) -> None:
        """Batch update balances."""
        for balance in balances:
            self._balances[balance.asset] = balance
        self._recalculate_equity()
        self._updated_at = datetime.now(timezone.utc)

    def set_allocations(
        self,
        allocations: list[Allocation],
        allocation_type: AllocationType | None = None,
    ) -> None:
        """Set portfolio target allocations."""
        self._allocations = allocations
        if allocation_type:
            self._allocation_type = allocation_type
        self._updated_at = datetime.now(timezone.utc)

    def needs_rebalance(self) -> bool:
        """Check if any allocation exceeds its rebalance threshold."""
        return any(a.needs_rebalance() for a in self._allocations)

    def update_risk_profile(self, risk_profile: RiskProfile) -> None:
        """Update risk metrics."""
        self._risk_profile = risk_profile
        self._updated_at = datetime.now(timezone.utc)

    def update_pnl(self, pnl: PnLSummary) -> None:
        """Update P&L summary."""
        self._pnl_summary = pnl
        self._updated_at = datetime.now(timezone.utc)

    def deactivate(self) -> None:
        """Deactivate the portfolio."""
        self._is_active = False
        self._updated_at = datetime.now(timezone.utc)

    def _recalculate_equity(self) -> None:
        """Recalculate total equity from all balances."""
        self._total_equity = sum(
            (b.total + b.usd_value for b in self._balances.values()),
            Decimal("0"),
        )
