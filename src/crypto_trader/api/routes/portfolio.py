"""Portfolio endpoints.

REST API for portfolio management, balance tracking,
and risk monitoring.
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from crypto_trader.api.deps.container import container
from crypto_trader.application.portfolio.services import (
    PortfolioCommandService,
    PortfolioQueryService,
)

router = APIRouter(prefix="/api/v1/portfolio", tags=["Portfolio"])


class CreatePortfolioRequest(BaseModel):
    name: str
    owner_id: str


class UpdateBalanceRequest(BaseModel):
    asset: str
    free: str = Field(..., description="Available balance as string")
    locked: str = Field("0", description="Locked balance as string")
    usd_value: str = Field("0", description="USD value as string")


def get_portfolio_query_service() -> PortfolioQueryService:
    return container.portfolio_query_service()  # type: ignore[no-any-return]

def get_portfolio_command_service() -> PortfolioCommandService:
    return container.portfolio_command_service()  # type: ignore[no-any-return]


@router.post("")
async def create_portfolio(
    request: CreatePortfolioRequest,
    service: PortfolioCommandService = Depends(get_portfolio_command_service),
) -> dict:
    """Create a new portfolio."""
    result = await service.create_portfolio(
        name=request.name,
        owner_id=request.owner_id,
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    portfolio = result.data
    return {
        "data": {
            "id": str(portfolio.id),
            "name": portfolio.name,
            "owner_id": portfolio.owner_id,
            "total_equity": str(portfolio.total_equity),
        }
    }


@router.get("")
async def get_portfolio(
    owner_id: str | None = None,
    portfolio_id: str | None = None,
    query_service: PortfolioQueryService = Depends(get_portfolio_query_service),
) -> dict:
    """Get portfolio by owner or portfolio ID."""
    if portfolio_id:
        result = await query_service.get_portfolio(portfolio_id)
    elif owner_id:
        result = await query_service.get_portfolio_by_owner(owner_id)
    else:
        raise HTTPException(status_code=400, detail="Provide owner_id or portfolio_id")

    if not result.success or result.data is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    portfolio = result.data
    return {
        "data": {
            "id": str(portfolio.id),
            "name": portfolio.name,
            "owner_id": portfolio.owner_id,
            "total_equity": str(portfolio.total_equity),
            "balances": {
                asset: {
                    "free": str(b.free),
                    "locked": str(b.locked),
                    "total": str(b.total),
                    "usd_value": str(b.usd_value),
                }
                for asset, b in portfolio.balances.items()
            },
            "created_at": portfolio._Portfolio__created_at.isoformat(),  # type: ignore[attr-defined]
        }
    }


@router.post("/{portfolio_id}/balance")
async def update_balance(
    portfolio_id: str,
    request: UpdateBalanceRequest,
    service: PortfolioCommandService = Depends(get_portfolio_command_service),
) -> dict:
    """Update an asset balance."""
    result = await service.update_balance(
        portfolio_id=portfolio_id,
        asset=request.asset,
        free=Decimal(request.free),
        locked=Decimal(request.locked),
        usd_value=Decimal(request.usd_value),
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return {"data": {"status": "updated"}}


@router.post("/{portfolio_id}/risk-check")
async def check_risk(
    portfolio_id: str,
    service: PortfolioCommandService = Depends(get_portfolio_command_service),
) -> dict:
    """Check portfolio risk thresholds."""
    result = await service.check_risk_thresholds(portfolio_id)
    return {"data": {"alerts": result.data or []}}
