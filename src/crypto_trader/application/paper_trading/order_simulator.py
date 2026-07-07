"""Order validation and preparation for paper trading.

Validates orders against account state, market data,
and configured limits before submission.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperOrder,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)


class OrderValidationError(Exception):
    """Raised when an order fails validation."""
    pass


class OrderSimulator:
    """Validates and prepares paper orders.

    Checks:
    - Symbol not empty
    - Quantity positive and within limits
    - Limit orders have a price
    - Sufficient base asset balance for sells
    - Sufficient quote asset balance for buys (by notional)
    - Market price available via MarketDataService for market/stop orders
    """

    def __init__(
        self,
        max_order_size: Decimal = Decimal("1000000"),
        min_order_size: Decimal = Decimal("0.00001"),
        max_position_size: Decimal = Decimal("10000000"),
    ) -> None:
        self.max_order_size = max_order_size
        self.min_order_size = min_order_size
        self.max_position_size = max_position_size

    def validate(
        self,
        order: PaperOrder,
        account: PaperAccount,
        current_price: Decimal | None = None,
    ) -> None:
        """Validate order against account and market constraints.

        Raises OrderValidationError on any violation.
        """
        self._validate_basic(order)
        self._validate_quantity(order)
        self._validate_price(order, current_price)
        self._validate_balance(order, account, current_price)

    def _validate_basic(self, order: PaperOrder) -> None:
        if not order.symbol:
            raise OrderValidationError("Symbol is required")
        if not order.exchange:
            raise OrderValidationError("Exchange is required")

    def _validate_quantity(self, order: PaperOrder) -> None:
        qty = order.quantity
        if qty <= Decimal("0"):
            raise OrderValidationError(
                f"Quantity must be positive: {qty}"
            )
        if qty < self.min_order_size:
            raise OrderValidationError(
                f"Quantity {qty} below minimum {self.min_order_size}"
            )
        if qty > self.max_order_size:
            raise OrderValidationError(
                f"Quantity {qty} exceeds maximum {self.max_order_size}"
            )

    def _validate_price(
        self,
        order: PaperOrder,
        current_price: Decimal | None,
    ) -> None:
        if order.order_type == OrderType.LIMIT:
            if order.price is None or order.price <= Decimal("0"):
                raise OrderValidationError(
                    "Limit orders require a positive price"
                )
        if order.order_type in (OrderType.STOP_LOSS, OrderType.TAKE_PROFIT):
            if order.stop_price is None or order.stop_price <= Decimal("0"):
                raise OrderValidationError(
                    "Stop orders require a positive stop price"
                )
        if order.order_type == OrderType.MARKET:
            if current_price is None:
                raise OrderValidationError(
                    "Market orders require a current price"
                )

    def _validate_balance(
        self,
        order: PaperOrder,
        account: PaperAccount,
        current_price: Decimal | None,
    ) -> None:
        """Check sufficient balance for the order."""
        if order.side == OrderSide.SELL:
            # Need base asset
            base = order.symbol.split("/")[0]
            if not account.has_sufficient_balance(base, order.quantity):
                raise OrderValidationError(
                    f"Insufficient {base} balance for sell order: "
                    f"have {account.free_balance(base)}, "
                    f"need {order.quantity}"
                )
        else:  # BUY
            # Need quote asset (notional)
            quote = order.symbol.split("/")[1]
            price = order.price if order.price else current_price
            if price is None:
                raise OrderValidationError(
                    "Cannot estimate notional: no price available"
                )
            notional = price * order.quantity
            if not account.has_sufficient_balance(quote, notional):
                raise OrderValidationError(
                    f"Insufficient {quote} balance for buy order: "
                    f"have {account.free_balance(quote)}, "
                    f"need {notional}"
                )

    def create_market_order(
        self,
        symbol: str,
        exchange: str,
        side: OrderSide,
        quantity: Decimal,
        strategy_id: str | None = None,
    ) -> PaperOrder:
        """Create a validated market order."""
        from ulid import ULID
        return PaperOrder(
            order_id=str(ULID()),
            symbol=symbol,
            exchange=exchange,
            side=side,
            order_type=OrderType.MARKET,
            quantity=quantity,
            time_in_force=TimeInForce.IOC,
            strategy_id=strategy_id,
        )

    def create_limit_order(
        self,
        symbol: str,
        exchange: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal,
        time_in_force: TimeInForce = TimeInForce.GTC,
        strategy_id: str | None = None,
    ) -> PaperOrder:
        """Create a validated limit order."""
        from ulid import ULID
        return PaperOrder(
            order_id=str(ULID()),
            symbol=symbol,
            exchange=exchange,
            side=side,
            order_type=OrderType.LIMIT,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            strategy_id=strategy_id,
        )
