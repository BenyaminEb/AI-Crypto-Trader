"""Trading endpoints.

REST API for order management, position tracking,
and strategy lifecycle.
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from crypto_trader.api.deps.container import container
from crypto_trader.application.trading.services import (
    TradingCommandService,
    TradingQueryService,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    StrategyType,
    TimeInForce,
)

router = APIRouter(prefix="/api/v1/trading", tags=["Trading"])


# ── Request/Response schemas ──────────────────────────────────

class PlaceOrderRequest(BaseModel):
    symbol: str
    exchange: str
    side: str = Field(pattern=r"^(BUY|SELL)$")
    order_type: str = Field(pattern=r"^(MARKET|LIMIT|STOP_LOSS|STOP_LOSS_LIMIT|TAKE_PROFIT)$")
    quantity: str  # Decimal as string for precision
    price: str | None = None
    stop_price: str | None = None
    time_in_force: str = "GTC"
    strategy_id: str | None = None


class StartStrategyRequest(BaseModel):
    name: str
    strategy_type: str = Field(pattern=r"^(MOMENTUM|MEAN_REVERSION|ARBITRAGE|GRID|DCA|CUSTOM)$")
    symbols: list[str]
    exchange: str
    description: str = ""
    parameters: dict | None = None


# ── Dependencies ──────────────────────────────────────────────

def get_trading_query_service() -> TradingQueryService:
    return container.trading_query_service()  # type: ignore[no-any-return]

def get_trading_command_service() -> TradingCommandService:
    return container.trading_command_service()  # type: ignore[no-any-return]


# ── Order Routes ──────────────────────────────────────────────

@router.post("/orders")
async def place_order(
    request: PlaceOrderRequest,
    trading_service: TradingCommandService = Depends(get_trading_command_service),
) -> dict:
    """Place a new trading order."""
    result = await trading_service.place_order(
        symbol=request.symbol,
        exchange=request.exchange,
        side=OrderSide(request.side),
        order_type=OrderType(request.order_type),
        quantity=Decimal(request.quantity),
        price=Decimal(request.price) if request.price else None,
        stop_price=Decimal(request.stop_price) if request.stop_price else None,
        time_in_force=TimeInForce(request.time_in_force),
        strategy_id=request.strategy_id,
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    order = result.data
    return {
        "data": {
            "id": str(order.id),
            "symbol": order.symbol,
            "exchange": order.exchange,
            "side": order.side.value,
            "order_type": order.order_type.value,
            "quantity": str(order.quantity),
            "price": str(order.price) if order.price else None,
            "status": order.status.value,
            "created_at": order.created_at.isoformat(),
        }
    }


@router.get("/orders")
async def list_orders(
    symbol: str | None = Query(None),
    exchange: str | None = Query(None),
    trading_service: TradingQueryService = Depends(get_trading_query_service),
) -> dict:
    """List orders with optional filters."""
    result = await trading_service.list_open_orders(symbol=symbol, exchange=exchange)
    orders = result.data or []
    return {
        "data": [
            {
                "id": str(o.id),
                "symbol": o.symbol,
                "exchange": o.exchange,
                "side": o.side.value,
                "order_type": o.order_type.value,
                "quantity": str(o.quantity),
                "filled": str(o.filled_quantity),
                "price": str(o.price) if o.price else None,
                "status": o.status.value,
                "created_at": o.created_at.isoformat(),
            }
            for o in orders
        ]
    }


@router.get("/orders/{order_id}")
async def get_order(
    order_id: str,
    trading_service: TradingQueryService = Depends(get_trading_query_service),
) -> dict:
    """Get order details by ID."""
    result = await trading_service.get_order(order_id)
    if not result.success or result.data is None:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")

    order = result.data
    return {
        "data": {
            "id": str(order.id),
            "symbol": order.symbol,
            "exchange": order.exchange,
            "side": order.side.value,
            "order_type": order.order_type.value,
            "quantity": str(order.quantity),
            "filled": str(order.filled_quantity),
            "remaining": str(order.remaining_quantity),
            "price": str(order.price) if order.price else None,
            "status": order.status.value,
            "created_at": order.created_at.isoformat(),
        }
    }


@router.post("/orders/{order_id}/cancel")
async def cancel_order(
    order_id: str,
    trading_service: TradingCommandService = Depends(get_trading_command_service),
) -> dict:
    """Cancel an open order."""
    result = await trading_service.cancel_order(order_id)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    return {"data": {"id": order_id, "status": "CANCELLED"}}


# ── Position Routes ───────────────────────────────────────────

@router.get("/positions")
async def list_positions(
    symbol: str | None = Query(None),
    exchange: str | None = Query(None),
    trading_service: TradingQueryService = Depends(get_trading_query_service),
) -> dict:
    """List open positions."""
    result = await trading_service.list_open_positions(symbol=symbol, exchange=exchange)
    positions = result.data or []
    return {
        "data": [
            {
                "id": str(p.id),
                "symbol": p.symbol,
                "exchange": p.exchange,
                "side": p.side.value,
                "quantity": str(p.quantity),
                "entry_price": str(p.entry_price),
                "current_price": str(p.current_price),
                "unrealized_pnl": str(p.unrealized_pnl),
                "status": p.status.value,
            }
            for p in positions
        ]
    }


# ── Strategy Routes ───────────────────────────────────────────

@router.post("/strategies")
async def start_strategy(
    request: StartStrategyRequest,
    trading_service: TradingCommandService = Depends(get_trading_command_service),
) -> dict:
    """Create and start a new trading strategy."""
    result = await trading_service.start_strategy(
        name=request.name,
        strategy_type=StrategyType(request.strategy_type),
        symbols=request.symbols,
        exchange=request.exchange,
        description=request.description,
        parameters=request.parameters,
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    strategy = result.data
    return {
        "data": {
            "id": str(strategy.id),
            "name": strategy.name,
            "type": strategy.strategy_type.value,
            "status": strategy.status.value,
            "symbols": strategy.symbols,
            "exchange": strategy.exchange,
        }
    }


@router.get("/strategies")
async def list_strategies(
    strategy_type: str | None = Query(None),
    trading_service: TradingQueryService = Depends(get_trading_query_service),
) -> dict:
    """List active strategies."""
    type_enum = None
    if strategy_type:
        try:
            type_enum = StrategyType(strategy_type.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid strategy type: {strategy_type}")

    result = await trading_service.get_active_strategies(strategy_type=type_enum)
    strategies = result.data or []
    return {
        "data": [
            {
                "id": str(s.id),
                "name": s.name,
                "type": s.strategy_type.value,
                "status": s.status.value,
                "symbols": s.symbols,
                "exchange": s.exchange,
                "win_rate": s.win_rate,
            }
            for s in strategies
        ]
    }


@router.post("/strategies/{strategy_id}/stop")
async def stop_strategy(
    strategy_id: str,
    trading_service: TradingCommandService = Depends(get_trading_command_service),
) -> dict:
    """Stop a running strategy."""
    result = await trading_service.stop_strategy(strategy_id)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return {"data": {"id": strategy_id, "status": "STOPPED"}}
