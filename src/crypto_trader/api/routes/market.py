"""Market data endpoints.

REST API for querying trading symbols, exchanges,
and market data.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from crypto_trader.api.deps.container import container
from crypto_trader.application.market.services import MarketQueryService
from crypto_trader.domain.market.value_objects import ExchangeType

router = APIRouter(prefix="/api/v1/market", tags=["Market"])


def get_market_query_service() -> MarketQueryService:
    """Dependency provider for market query service."""
    return container.market_query_service()  # type: ignore[no-any-return]


@router.get("/symbols")
async def list_symbols(
    exchange: str | None = Query(None, description="Filter by exchange"),
    query: str | None = Query(None, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    market_service: MarketQueryService = Depends(get_market_query_service),
) -> dict:
    """List available trading symbols."""
    if query:
        result = await market_service.search_symbols(query, limit=limit)
    else:
        result = await market_service.list_active_symbols(exchange=exchange)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    symbols = result.data or []
    return {
        "data": [
            {
                "id": str(s.id),
                "code": s.code.code,
                "base_asset": s.base_asset,
                "quote_asset": s.quote_asset,
                "exchange": s.exchange_id,
                "is_active": s.is_active,
                "status": s.status,
                "price_precision": s.price_precision,
                "quantity_precision": s.quantity_precision,
            }
            for s in symbols
        ],
        "total": len(symbols),
    }


@router.get("/symbols/{symbol_code}")
async def get_symbol(
    symbol_code: str,
    market_service: MarketQueryService = Depends(get_market_query_service),
) -> dict:
    """Get details for a specific trading symbol."""
    result = await market_service.get_symbol(symbol_code)
    if not result.success:
        raise HTTPException(status_code=404, detail=result.error)

    symbol = result.data
    if symbol is None:
        raise HTTPException(status_code=404, detail=f"Symbol {symbol_code} not found")

    return {
        "data": {
            "id": str(symbol.id),
            "code": symbol.code.code,
            "base_asset": symbol.base_asset,
            "quote_asset": symbol.quote_asset,
            "exchange": symbol.exchange_id,
            "is_active": symbol.is_active,
            "status": symbol.status,
        }
    }


@router.get("/exchanges")
async def list_exchanges(
    exchange_type: str | None = Query(None, description="Filter by type"),
    market_service: MarketQueryService = Depends(get_market_query_service),
) -> dict:
    """List available exchanges."""
    exchange_type_enum = None
    if exchange_type:
        try:
            exchange_type_enum = ExchangeType[exchange_type.upper()]
        except KeyError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid exchange type: {exchange_type}",
            )

    result = await market_service.list_exchanges(exchange_type=exchange_type_enum)
    exchanges = result.data or []
    return {
        "data": [
            {
                "id": str(e.id),
                "name": e.name,
                "type": e.exchange_type.name,
                "is_testnet": e.is_testnet,
                "is_active": e.is_active,
            }
            for e in exchanges
        ]
    }
