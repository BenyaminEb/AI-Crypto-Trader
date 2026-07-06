"""Trading application services.

Coordinates order placement, position management,
and strategy execution.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from crypto_trader.application.common import ApplicationService, UseCaseResult
from crypto_trader.domain.common.repository import UnitOfWork
from crypto_trader.domain.trading.entities import (
    Order,
    OrderId,
    Position,
    PositionId,
    Strategy,
    StrategyId,
    Trade,
)
from crypto_trader.domain.trading.events import (
    OrderCancelled,
    OrderFilled,
    OrderPlaced,
    OrderRejected,
    PositionClosed,
    PositionOpened,
    StrategyStarted,
    StrategyStopped,
    TradeExecuted,
)
from crypto_trader.domain.trading.repository import TradingRepository
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    PositionStatus,
    StrategyStatus,
    StrategyType,
    TimeInForce,
)


class TradingQueryService:
    """Query service for trading data."""

    def __init__(self, trading_repository: TradingRepository) -> None:
        self._trading_repo = trading_repository

    async def get_order(self, order_id: str) -> UseCaseResult[Order | None]:
        """Get an order by its ID."""
        order = await self._trading_repo.get_or_none(OrderId(order_id))
        return UseCaseResult(data=order)

    async def list_open_orders(
        self,
        symbol: str | None = None,
        exchange: str | None = None,
    ) -> UseCaseResult[Sequence[Order]]:
        """List all open orders."""
        orders = await self._trading_repo.get_open_orders(
            symbol=symbol, exchange=exchange
        )
        return UseCaseResult(data=orders)

    async def get_position(self, position_id: str) -> UseCaseResult[Position | None]:
        """Get a position by its ID."""
        position = await self._trading_repo.get_position(position_id)
        return UseCaseResult(data=position)

    async def list_open_positions(
        self,
        symbol: str | None = None,
        exchange: str | None = None,
    ) -> UseCaseResult[Sequence[Position]]:
        """List all open positions."""
        positions = await self._trading_repo.get_open_positions(
            symbol=symbol, exchange=exchange
        )
        return UseCaseResult(data=positions)

    async def get_active_strategies(
        self,
        strategy_type: StrategyType | None = None,
    ) -> UseCaseResult[Sequence[Strategy]]:
        """List all active strategies."""
        strategies = await self._trading_repo.get_active_strategies(
            strategy_type=strategy_type
        )
        return UseCaseResult(data=strategies)


class TradingCommandService(ApplicationService):
    """Command service for trading operations."""

    def __init__(
        self,
        uow: UnitOfWork,
        trading_repository: TradingRepository,
    ) -> None:
        super().__init__(uow)
        self._trading_repo = trading_repository

    async def place_order(
        self,
        symbol: str,
        exchange: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: Decimal,
        price: Decimal | None = None,
        stop_price: Decimal | None = None,
        time_in_force: TimeInForce = TimeInForce.GTC,
        client_order_id: str | None = None,
        strategy_id: str | None = None,
    ) -> UseCaseResult[Order]:
        """Place a new trading order."""
        try:
            order = Order(
                symbol=symbol,
                exchange=exchange,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
                time_in_force=time_in_force,
                client_order_id=client_order_id,
                strategy_id=strategy_id,
            )
            order.record_event(
                OrderPlaced(
                    order_id=str(order.id),
                    symbol=symbol,
                    exchange=exchange,
                    side=side,
                    order_type=order_type,
                    quantity=quantity,
                    price=price,
                    strategy_id=strategy_id,
                )
            )
            await self._trading_repo.add(order)
            await self.uow.commit()
            return UseCaseResult(data=order)
        except ValueError as e:
            return UseCaseResult(success=False, error=str(e), error_code="INVALID_ORDER")

    async def cancel_order(
        self,
        order_id: str,
        reason: str | None = None,
    ) -> UseCaseResult[Order]:
        """Cancel an existing order."""
        try:
            order = await self._trading_repo.get(OrderId(order_id))
            order.cancel(reason=reason)
            order.record_event(
                OrderCancelled(
                    order_id=str(order.id),
                    symbol=order.symbol,
                    exchange=order.exchange,
                    original_quantity=order.quantity,
                    cancelled_quantity=order.remaining_quantity,
                    reason=reason,
                )
            )
            await self._trading_repo.update(order)
            await self.uow.commit()
            return UseCaseResult(data=order)
        except ValueError as e:
            return UseCaseResult(success=False, error=str(e), error_code="CANCEL_FAILED")

    async def start_strategy(
        self,
        name: str,
        strategy_type: StrategyType,
        symbols: list[str],
        exchange: str,
        config: dict | None = None,
        parameters: dict | None = None,
        description: str = "",
    ) -> UseCaseResult[Strategy]:
        """Create and start a new trading strategy."""
        try:
            strategy = Strategy(
                name=name,
                strategy_type=strategy_type,
                symbols=symbols,
                exchange=exchange,
                config=config,
                parameters=parameters,
                description=description,
            )
            strategy.start()
            strategy.record_event(
                StrategyStarted(
                    strategy_id=str(strategy.id),
                    name=name,
                    strategy_type=strategy_type,
                    symbols=symbols,
                    exchange=exchange,
                )
            )
            await self._trading_repo.add_strategy(strategy)
            await self.uow.commit()
            return UseCaseResult(data=strategy)
        except Exception as e:
            return UseCaseResult(success=False, error=str(e), error_code="STRATEGY_START_FAILED")

    async def stop_strategy(
        self,
        strategy_id: str,
    ) -> UseCaseResult[Strategy]:
        """Stop an active strategy."""
        try:
            strategy = await self._trading_repo.get_strategy(strategy_id)
            if strategy is None:
                return UseCaseResult(
                    success=False,
                    error=f"Strategy {strategy_id} not found",
                    error_code="NOT_FOUND",
                )
            strategy.stop()
            strategy.record_event(
                StrategyStopped(
                    strategy_id=str(strategy.id),
                    name=strategy.name,
                    reason="User requested stop",
                )
            )
            await self._trading_repo.update_strategy(strategy)
            await self.uow.commit()
            return UseCaseResult(data=strategy)
        except Exception as e:
            return UseCaseResult(success=False, error=str(e), error_code="STRATEGY_STOP_FAILED")
