"""Execution simulation — order matching, fills, partial fills.

Simulates exchange matching logic:
- Market orders fill immediately at current price (+ slippage)
- Limit orders fill when bid/ask crosses limit price
- Stop orders trigger when mark price crosses stop price
- IOC/FOK handle partial/no-fill expiry
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.paper_trading.commission import (
    FeeModel,
    default_fee_model,
)
from crypto_trader.application.paper_trading.models import (
    PaperExecutionReport,
    PaperOrder,
    PaperTrade,
)
from crypto_trader.application.paper_trading.slippage import (
    SlippageModel,
    default_slippage_model,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)

from ulid import ULID


class ExecutionSimulator:
    """Simulates order execution against market data.

    Pure logic — no side effects. Returns execution reports
    and trades. Caller applies balance/position changes.
    """

    def __init__(
        self,
        fee_model: FeeModel | None = None,
        slippage_model: SlippageModel | None = None,
    ) -> None:
        self.fee_model = fee_model or default_fee_model()
        self.slippage_model = slippage_model or default_slippage_model()

    def execute_market(
        self,
        order: PaperOrder,
        current_price: Decimal,
        orderbook_bids: list[tuple[str, str]] | None = None,
        orderbook_asks: list[tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Execute a market order immediately.

        Returns {report, trades: list[PaperTrade]}.
        """
        if order.order_type != OrderType.MARKET:
            raise ValueError(
                f"Expected MARKET order, got {order.order_type}"
            )

        slippage_offset = self.slippage_model.calculate_slippage(
            current_price,
            order.quantity,
            orderbook_bids,
            orderbook_asks,
        )

        if order.side == OrderSide.BUY:
            fill_price = current_price + slippage_offset
        else:
            fill_price = current_price - slippage_offset

        fill_price = max(fill_price, Decimal("0"))
        fill_quantity = order.quantity
        notional = fill_price * fill_quantity
        commission = self.fee_model.calculate_commission(
            notional, is_maker=False
        )

        trade = PaperTrade(
            trade_id=str(ULID()),
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            price=fill_price,
            quantity=fill_quantity,
            commission=commission,
            slippage=slippage_offset,
        )

        report = PaperExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            status=OrderStatus.FILLED,
            filled_quantity=fill_quantity,
            remaining_quantity=Decimal("0"),
            last_filled_price=fill_price,
            last_filled_quantity=fill_quantity,
            cumulative_commission=commission,
        )

        return {"report": report, "trades": [trade]}

    def execute_limit(
        self,
        order: PaperOrder,
        current_price: Decimal,
    ) -> dict[str, Any]:
        """Check if a limit order should fill.

        BUY limit fills when current_price <= order.price.
        SELL limit fills when current_price >= order.price.

        Returns dict with report + trades (empty list if no fill).
        """
        if order.order_type != OrderType.LIMIT:
            raise ValueError(
                f"Expected LIMIT order, got {order.order_type}"
            )
        if order.price is None:
            raise ValueError("Limit order has no price")

        should_fill = (
            (order.side == OrderSide.BUY and current_price <= order.price)
            or (order.side == OrderSide.SELL and current_price >= order.price)
        )

        if not should_fill:
            return {
                "report": PaperExecutionReport(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    exchange=order.exchange,
                    side=order.side,
                    order_type=order.order_type,
                    status=order.status,
                    filled_quantity=order.filled_quantity,
                    remaining_quantity=order.remaining_quantity,
                ),
                "trades": [],
            }

        fill_price = order.price
        fill_quantity = order.remaining_quantity
        notional = fill_price * fill_quantity
        commission = self.fee_model.calculate_commission(
            notional, is_maker=True
        )

        trade = PaperTrade(
            trade_id=str(ULID()),
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            price=fill_price,
            quantity=fill_quantity,
            commission=commission,
        )

        new_filled = order.filled_quantity + fill_quantity
        is_full = new_filled >= order.quantity
        report = PaperExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            status=OrderStatus.FILLED if is_full else OrderStatus.PARTIALLY_FILLED,
            filled_quantity=new_filled,
            remaining_quantity=order.quantity - new_filled,
            last_filled_price=fill_price,
            last_filled_quantity=fill_quantity,
            cumulative_commission=commission,
        )

        return {"report": report, "trades": [trade]}

    def check_stop_order(
        self,
        order: PaperOrder,
        current_price: Decimal,
    ) -> dict[str, Any]:
        """Check if a stop/take-profit order should trigger.

        STOP_LOSS BUY triggers when current_price >= stop_price.
        STOP_LOSS SELL triggers when current_price <= stop_price.
        TAKE_PROFIT BUY triggers when current_price <= stop_price.
        TAKE_PROFIT SELL triggers when current_price >= stop_price.

        Returns dict with report + trades (empty if not triggered).
        Triggered stop orders become market fills at current price.
        """
        if order.stop_price is None:
            raise ValueError("Stop order has no stop_price")

        triggered = self._is_triggered(order, current_price)

        if not triggered:
            return {
                "report": PaperExecutionReport(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    exchange=order.exchange,
                    side=order.side,
                    order_type=order.order_type,
                    status=order.status,
                    filled_quantity=order.filled_quantity,
                    remaining_quantity=order.remaining_quantity,
                ),
                "trades": [],
            }

        # Triggered — execute as market
        fill_price = current_price
        fill_quantity = order.remaining_quantity
        notional = fill_price * fill_quantity
        commission = self.fee_model.calculate_commission(
            notional, is_maker=False
        )

        trade = PaperTrade(
            trade_id=str(ULID()),
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            price=fill_price,
            quantity=fill_quantity,
            commission=commission,
        )

        report = PaperExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            status=OrderStatus.FILLED,
            filled_quantity=order.filled_quantity + fill_quantity,
            remaining_quantity=Decimal("0"),
            last_filled_price=fill_price,
            last_filled_quantity=fill_quantity,
            cumulative_commission=commission,
        )

        return {"report": report, "trades": [trade]}

    def _is_triggered(
        self,
        order: PaperOrder,
        current_price: Decimal,
    ) -> bool:
        """Determine if a conditional order triggers at current price."""
        sp = order.stop_price
        if sp is None:
            return False
        if order.order_type == OrderType.STOP_LOSS:
            return (
                (order.side == OrderSide.BUY and current_price >= sp)
                or (order.side == OrderSide.SELL and current_price <= sp)
            )
        if order.order_type == OrderType.TAKE_PROFIT:
            return (
                (order.side == OrderSide.BUY and current_price <= sp)
                or (order.side == OrderSide.SELL and current_price >= sp)
            )
        return False
