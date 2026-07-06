"""Portfolio application services.

Coordinates portfolio management, balance tracking,
and risk assessment operations.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from crypto_trader.application.common import ApplicationService, UseCaseResult
from crypto_trader.domain.common.repository import UnitOfWork
from crypto_trader.domain.portfolio.entities import (
    Balance,
    Portfolio,
    PortfolioId,
    RiskProfile,
)
from crypto_trader.domain.portfolio.events import (
    BalanceUpdated,
    RiskThresholdBreached,
)
from crypto_trader.domain.portfolio.repository import PortfolioRepository
from crypto_trader.domain.portfolio.value_objects import AllocationType, RiskTier


class PortfolioQueryService:
    """Query service for portfolio data."""

    def __init__(self, portfolio_repository: PortfolioRepository) -> None:
        self._portfolio_repo = portfolio_repository

    async def get_portfolio(self, portfolio_id: str) -> UseCaseResult[Portfolio | None]:
        """Get a portfolio by its ID."""
        portfolio = await self._portfolio_repo.get_or_none(PortfolioId(portfolio_id))
        return UseCaseResult(data=portfolio)

    async def get_portfolio_by_owner(
        self, owner_id: str
    ) -> UseCaseResult[Portfolio | None]:
        """Get a portfolio by owner ID."""
        portfolio = await self._portfolio_repo.get_by_owner(owner_id)
        return UseCaseResult(data=portfolio)


class PortfolioCommandService(ApplicationService):
    """Command service for portfolio operations."""

    def __init__(
        self,
        uow: UnitOfWork,
        portfolio_repository: PortfolioRepository,
    ) -> None:
        super().__init__(uow)
        self._portfolio_repo = portfolio_repository

    async def create_portfolio(
        self,
        name: str,
        owner_id: str,
        allocation_type: AllocationType = AllocationType.EQUAL_WEIGHT,
        risk_tier: RiskTier = RiskTier.MODERATE,
    ) -> UseCaseResult[Portfolio]:
        """Create a new portfolio."""
        try:
            portfolio = Portfolio(
                name=name,
                owner_id=owner_id,
                allocation_type=allocation_type,
                risk_tier=risk_tier,
            )
            await self._portfolio_repo.add(portfolio)
            await self.uow.commit()
            return UseCaseResult(data=portfolio)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="PORTFOLIO_CREATE_FAILED",
            )

    async def update_balance(
        self,
        portfolio_id: str,
        asset: str,
        free: Decimal,
        locked: Decimal,
        usd_value: Decimal = Decimal("0"),
    ) -> UseCaseResult[Portfolio]:
        """Update an asset balance in the portfolio."""
        try:
            portfolio = await self._portfolio_repo.get(PortfolioId(portfolio_id))
            balance = Balance(
                asset=asset,
                free=free,
                locked=locked,
                total=free + locked,
                usd_value=usd_value,
            )
            portfolio.update_balance(balance)
            portfolio.record_event(
                BalanceUpdated(
                    portfolio_id=str(portfolio.id),
                    asset=asset,
                    free=free,
                    locked=locked,
                    total=balance.total,
                    usd_value=usd_value,
                )
            )
            await self._portfolio_repo.update(portfolio)
            await self.uow.commit()
            return UseCaseResult(data=portfolio)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="BALANCE_UPDATE_FAILED",
            )

    async def check_risk_thresholds(
        self,
        portfolio_id: str,
    ) -> UseCaseResult[list[str]]:
        """Check portfolio risk and alert on breaches."""
        try:
            portfolio = await self._portfolio_repo.get(PortfolioId(portfolio_id))
            alerts: list[str] = []
            risk = portfolio.risk_profile

            # Example thresholds (no business logic — just framework)
            if risk.max_drawdown > Decimal("20"):
                alerts.append("Max drawdown exceeded 20%")
                portfolio.record_event(
                    RiskThresholdBreached(
                        portfolio_id=str(portfolio.id),
                        metric="max_drawdown",
                        threshold=Decimal("20"),
                        current_value=risk.max_drawdown,
                        severity="CRITICAL",
                    )
                )

            if risk.margin_usage_percent > Decimal("80"):
                alerts.append("Margin usage exceeded 80%")
                portfolio.record_event(
                    RiskThresholdBreached(
                        portfolio_id=str(portfolio.id),
                        metric="margin_usage",
                        threshold=Decimal("80"),
                        current_value=risk.margin_usage_percent,
                        severity="WARNING",
                    )
                )

            if alerts:
                await self._portfolio_repo.update(portfolio)
                await self.uow.commit()

            return UseCaseResult(data=alerts)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="RISK_CHECK_FAILED",
            )
