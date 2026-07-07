"""Paper Trading Engine — main orchestrator.

Uses ONLY MarketDataService for market data.
Coordinates OrderSimulator, ExecutionSimulator,
PortfolioTracker, and PaperPositionManager.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Callable

from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.paper_trading.commission import FeeModel
from crypto_trader.application.paper_trading.events import (
    PaperOrderCancelled,
    PaperOrderExpired,
    PaperOrderFilled,
    PaperOrderPlaced,
    PaperOrderRejected,
    PaperSettlement,
)
from crypto_trader.application.paper_trading.execution import (
    ExecutionSimulator,
)
from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperExecutionReport,
    PaperOrder,
    PaperTrade,
)
from crypto_trader.application.paper_trading.order_simulator import (
    OrderSimulator,
    OrderValidationError,
)
from crypto_trader.application.paper_trading.portfolio import (
    PortfolioTracker,
)
from crypto_trader.application.paper_trading.position_manager import (
    PaperPositionManager,
)
from crypto_trader.application.paper_trading.slippage import SlippageModel
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    TimeInForce,
)

from ulid import ULID


class PaperTradingEngine:
    """Main paper trading orchestrator.

    Entry point for all paper trading operations.
    Strategies interact with this engine instead of
    real exchange gateways.

    Flow:
    1. place_order() validates via OrderSimulator
    2. ExecutionSimulator matches/fills
    3. PortfolioTracker updates balances
    4. PaperPositionManager updates positions
    5. Events emitted for external consumers
    """

    def __init__(
        self,
        market_data: MarketDataService,
        account: PaperAccount | None = None,
        order_simulator: OrderSimulator | None = None,
        execution_simulator: ExecutionSimulator | None = None,
        portfolio_tracker: PortfolioTracker | None = None,
        position_manager: PaperPositionManager | None = None,
    ) -> None:
        self.market_data = market_data
        self._order_simulator = order_simulator or OrderSimulator()
        self._execution = execution_simulator or ExecutionSimulator()
        self._position_manager = position_manager or PaperPositionManager()
        self._account = account or PaperAccount(
            account_id=str(ULID()),
            exchange="paper",
        )
        self._portfolio = portfolio_tracker or PortfolioTracker(self._account)
        self._active_orders: dict[str, PaperOrder] = {}
        self._filled_orders: list[PaperOrder] = []
        self._events: list[Any] = []
        self._callbacks: dict[str, list[Callable]] = {}
        self._running: bool = True

        # Stop / Take-profit / Trailing stop tracking
        self._stop_orders: dict[str, PaperOrder] = {}       # position_id -> stop order
        self._take_profit_orders: dict[str, PaperOrder] = {} # position_id -> tp order
        self._trailing_stops: dict[str, dict[str, Any]] = {} # position_id -> {trail_pct, peak_price, side}

        # History
        self._trade_history: list[PaperTrade] = []
        self._equity_history: list[dict[str, Any]] = []
        self._wallet_history: list[dict[str, Any]] = []

        # Drawdown tracking
        self._peak_equity: Decimal = self._account.total_equity

    # ── Properties ──────────────────────────────────────────────

    @property
    def account(self) -> PaperAccount:
        return self._account

    @property
    def portfolio(self) -> PortfolioTracker:
        return self._portfolio

    @property
    def position_manager(self) -> PaperPositionManager:
        return self._position_manager

    @property
    def active_orders(self) -> dict[str, PaperOrder]:
        return dict(self._active_orders)

    @property
    def filled_orders(self) -> list[PaperOrder]:
        return list(self._filled_orders)

    @property
    def events(self) -> list[Any]:
        evts = list(self._events)
        self._events.clear()
        return evts

    @property
    def is_running(self) -> bool:
        return self._running

    # ── Stop / TP / TS Properties ─────────────────────────

    @property
    def stop_orders(self) -> dict[str, PaperOrder]:
        return dict(self._stop_orders)

    @property
    def take_profit_orders(self) -> dict[str, PaperOrder]:
        return dict(self._take_profit_orders)

    @property
    def trailing_stops(self) -> dict[str, dict[str, Any]]:
        return dict(self._trailing_stops)

    def clear_position_stops(self, position_id: str) -> None:
        """Remove all stop/TP/TS tracking for a closed position."""
        self._stop_orders.pop(position_id, None)
        self._take_profit_orders.pop(position_id, None)
        self._trailing_stops.pop(position_id, None)

    # ── History Properties ────────────────────────────────

    @property
    def trade_history(self) -> tuple[PaperTrade, ...]:
        return tuple(self._trade_history)

    @property
    def equity_history(self) -> tuple[dict, ...]:
        return tuple(self._equity_history)

    @property
    def wallet_history(self) -> tuple[dict, ...]:
        return tuple(self._wallet_history)

    # ── Drawdown ──────────────────────────────────────────

    @property
    def peak_equity(self) -> Decimal:
        return self._peak_equity

    @property
    def drawdown_pct(self) -> Decimal:
        """Drawdown from peak equity as percentage."""
        current = self._account.total_equity
        if self._peak_equity <= Decimal("0"):
            return Decimal("0")
        return ((self._peak_equity - current) / self._peak_equity) * Decimal("100")

    # ── Lifecycle ───────────────────────────────────────────────

    def start(self) -> None:
        """Start the paper trading engine."""
        self._running = True

    def stop(self) -> None:
        """Stop the paper trading engine."""
        self._running = False

    def reset(self) -> None:
        """Reset engine to initial state."""
        self._active_orders.clear()
        self._filled_orders.clear()
        self._events.clear()
        self._position_manager.clear()
        self._stop_orders.clear()
        self._take_profit_orders.clear()
        self._trailing_stops.clear()
        self._trade_history.clear()
        self._equity_history.clear()
        self._wallet_history.clear()
        self._account = PaperAccount(
            account_id=str(ULID()),
            exchange="paper",
        )
        self._portfolio.reset(self._account)
        self._peak_equity = self._account.total_equity

    # ── Order Management ────────────────────────────────────────

    async def place_order(self, order: PaperOrder) -> PaperExecutionReport:
        """Validate and place a paper order.

        Returns execution report. Validation errors raised
        as OrderValidationError.
        """
        if not self._running:
            raise RuntimeError("PaperTradingEngine is stopped")

        # Fetch current price for market/stop validation
        current_price = await self._get_current_price(
            order.exchange, order.symbol
        )

        # Validate
        self._order_simulator.validate(order, self._account, current_price)

        if current_price is None and order.order_type == OrderType.MARKET:
            raise OrderValidationError(
                "Cannot execute market order: no market data"
            )

        # Execute based on order type
        orderbook = None
        if order.order_type in (OrderType.MARKET, OrderType.LIMIT):
            try:
                snap = await self.market_data.get_market_snapshot(
                    order.exchange, order.symbol
                )
                if snap.orderbook:
                    orderbook = snap.orderbook
            except Exception:
                pass  # Continue without order book

        result = await self._execute_order(order, current_price, orderbook)
        report = result["report"]
        trades = result["trades"]

        # Track order
        if report.status in (OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED):
            filled = order.quantity if report.status == OrderStatus.FILLED else report.filled_quantity
            updated_order = PaperOrder(
                order_id=order.order_id,
                symbol=order.symbol,
                exchange=order.exchange,
                side=order.side,
                order_type=order.order_type,
                quantity=order.quantity,
                price=order.price,
                stop_price=order.stop_price,
                time_in_force=order.time_in_force,
                strategy_id=order.strategy_id,
                status=report.status,
                filled_quantity=report.filled_quantity,
            )
            if report.status == OrderStatus.FILLED:
                self._filled_orders.append(updated_order)
            else:
                self._active_orders[order.order_id] = updated_order
        elif report.status == OrderStatus.REJECTED:
            self._events.append(
                PaperOrderRejected(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    exchange=order.exchange,
                    reason=report.reject_reason or "Unknown",
                )
            )
            return report
        else:
            self._active_orders[order.order_id] = order

        # Apply trades to portfolio and positions
        self._portfolio.apply_trades(trades)
        for trade in trades:
            self._position_manager.apply_trade(trade, order.strategy_id)
            self._trade_history.append(trade)

        # Emit events
        self._emit_order_events(order, report, trades)

        return report

    async def _execute_order(
        self,
        order: PaperOrder,
        current_price: Decimal | None,
        orderbook: Any | None,
    ) -> dict[str, Any]:
        """Route order to appropriate execution handler."""
        if order.order_type == OrderType.MARKET:
            if current_price is None:
                raise OrderValidationError("No price for market order")
            orderbook_bids = (
                [(str(b.price.value), str(b.quantity.value))
                 for b in orderbook.bids]
                if orderbook and hasattr(orderbook, 'bids')
                else None
            )
            orderbook_asks = (
                [(str(a.price.value), str(a.quantity.value))
                 for a in orderbook.asks]
                if orderbook and hasattr(orderbook, 'asks')
                else None
            )
            return self._execution.execute_market(
                order, current_price, orderbook_bids, orderbook_asks
            )

        if order.order_type == OrderType.LIMIT:
            if current_price is None:
                return {
                    "report": PaperExecutionReport(
                        order_id=order.order_id,
                        symbol=order.symbol,
                        exchange=order.exchange,
                        side=order.side,
                        order_type=order.order_type,
                        status=OrderStatus.NEW,
                        filled_quantity=Decimal("0"),
                        remaining_quantity=order.quantity,
                    ),
                    "trades": [],
                }
            return self._execution.execute_limit(order, current_price)

        if order.order_type in (OrderType.STOP_LOSS, OrderType.TAKE_PROFIT):
            if current_price is None:
                return {
                    "report": PaperExecutionReport(
                        order_id=order.order_id,
                        symbol=order.symbol,
                        exchange=order.exchange,
                        side=order.side,
                        order_type=order.order_type,
                        status=OrderStatus.NEW,
                        filled_quantity=Decimal("0"),
                        remaining_quantity=order.quantity,
                    ),
                    "trades": [],
                }
            return self._execution.check_stop_order(order, current_price)

        raise ValueError(f"Unsupported order type: {order.order_type}")

    def _emit_order_events(
        self,
        order: PaperOrder,
        report: PaperExecutionReport,
        trades: list[PaperTrade],
    ) -> None:
        """Emit events for order lifecycle."""
        self._events.append(
            PaperOrderPlaced(
                order_id=order.order_id,
                symbol=order.symbol,
                exchange=order.exchange,
                side=order.side,
                order_type=order.order_type,
                quantity=order.quantity,
                price=order.price,
                strategy_id=order.strategy_id,
            )
        )

        for trade in trades:
            self._events.append(
                PaperOrderFilled(
                    order_id=trade.order_id,
                    trade_id=trade.trade_id,
                    symbol=trade.symbol,
                    exchange=trade.exchange,
                    side=trade.side,
                    fill_price=trade.price,
                    fill_quantity=trade.quantity,
                    remaining_quantity=report.remaining_quantity,
                    commission=trade.commission,
                    slippage=trade.slippage,
                )
            )

        if report.status == OrderStatus.REJECTED:
            self._events.append(
                PaperOrderRejected(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    exchange=order.exchange,
                    reason=report.reject_reason or "Unknown",
                )
            )

    async def cancel_order(self, order_id: str) -> PaperExecutionReport | None:
        """Cancel an active order."""
        order = self._active_orders.pop(order_id, None)
        if order is None:
            return None

        report = PaperExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            status=OrderStatus.CANCELLED,
            filled_quantity=order.filled_quantity,
            remaining_quantity=order.remaining_quantity,
        )

        self._events.append(
            PaperOrderCancelled(
                order_id=order.order_id,
                symbol=order.symbol,
                exchange=order.exchange,
                cancelled_quantity=order.remaining_quantity,
            )
        )

        self._filled_orders.append(order)

        return report

    async def cancel_all_orders(self) -> list[PaperExecutionReport]:
        """Cancel all active orders."""
        reports = []
        for order_id in list(self._active_orders.keys()):
            report = await self.cancel_order(order_id)
            if report:
                reports.append(report)
        return reports

    async def modify_order(
        self,
        order_id: str,
        quantity: Decimal | None = None,
        price: Decimal | None = None,
    ) -> PaperExecutionReport | None:
        """Modify an existing active order (cancel + replace)."""
        order = self._active_orders.get(order_id)
        if order is None:
            return None

        # Cancel old
        await self.cancel_order(order_id)

        # Place new with updated params
        new_order = PaperOrder(
            order_id=str(ULID()),
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            quantity=quantity or order.quantity,
            price=price or order.price,
            stop_price=order.stop_price,
            time_in_force=order.time_in_force,
            strategy_id=order.strategy_id,
        )

        return await self.place_order(new_order)

    # ── Stop Loss / Take Profit / Trailing Stop ─────────────────

    def set_stop_loss(
        self,
        position_id: str,
        stop_price: Decimal,
    ) -> None:
        """Attach a stop-loss order to an open position."""
        pos = self._position_manager.positions.get(position_id)
        if pos is None or not pos.is_open:
            raise ValueError(f"Position {position_id} not found or not open")

        order = PaperOrder(
            order_id=str(ULID()),
            symbol=pos.symbol,
            exchange=pos.exchange,
            side=OrderSide.SELL if pos.side == PositionSide.LONG else OrderSide.BUY,
            order_type=OrderType.STOP_LOSS,
            quantity=pos.quantity,
            stop_price=stop_price,
            strategy_id=None,
        )
        self._stop_orders[position_id] = order

    def set_take_profit(
        self,
        position_id: str,
        tp_price: Decimal,
    ) -> None:
        """Attach a take-profit order to an open position."""
        pos = self._position_manager.positions.get(position_id)
        if pos is None or not pos.is_open:
            raise ValueError(f"Position {position_id} not found or not open")

        order = PaperOrder(
            order_id=str(ULID()),
            symbol=pos.symbol,
            exchange=pos.exchange,
            side=OrderSide.SELL if pos.side == PositionSide.LONG else OrderSide.BUY,
            order_type=OrderType.TAKE_PROFIT,
            quantity=pos.quantity,
            stop_price=tp_price,
            strategy_id=None,
        )
        self._take_profit_orders[position_id] = order

    def set_trailing_stop(
        self,
        position_id: str,
        trail_pct: Decimal,
    ) -> None:
        """Attach a trailing stop to an open position.

        trail_pct is percentage away from peak price
        (e.g. Decimal('5') means 5% trail).
        """
        pos = self._position_manager.positions.get(position_id)
        if pos is None or not pos.is_open:
            raise ValueError(f"Position {position_id} not found or not open")

        self._trailing_stops[position_id] = {
            "trail_pct": trail_pct,
            "peak_price": pos.current_price,
            "side": pos.side,
            "position_id": position_id,
            "symbol": pos.symbol,
            "exchange": pos.exchange,
        }

    def check_stops(self) -> list[PaperExecutionReport]:
        """Check all stop/TP/trailing-stop orders against current prices.

        Call after each price update. Returns list of triggered reports.
        """
        reports: list[PaperExecutionReport] = []

        # 1. Fixed stop-loss orders
        for pos_id, stop_order in list(self._stop_orders.items()):
            pos = self._position_manager.positions.get(pos_id)
            if pos is None or not pos.is_open:
                self._stop_orders.pop(pos_id, None)
                continue

            triggered = False
            if pos.side == PositionSide.LONG and pos.current_price <= stop_order.stop_price:
                triggered = True
            elif pos.side == PositionSide.SHORT and pos.current_price >= stop_order.stop_price:
                triggered = True

            if triggered:
                self._stop_orders.pop(pos_id, None)
                report = self._close_position_at_price(pos, pos.current_price)
                if report:
                    reports.append(report)

        # 2. Fixed take-profit orders
        for pos_id, tp_order in list(self._take_profit_orders.items()):
            pos = self._position_manager.positions.get(pos_id)
            if pos is None or not pos.is_open:
                self._take_profit_orders.pop(pos_id, None)
                continue

            triggered = False
            if pos.side == PositionSide.LONG and pos.current_price >= tp_order.stop_price:
                triggered = True
            elif pos.side == PositionSide.SHORT and pos.current_price <= tp_order.stop_price:
                triggered = True

            if triggered:
                self._take_profit_orders.pop(pos_id, None)
                report = self._close_position_at_price(pos, pos.current_price)
                if report:
                    reports.append(report)

        # 3. Trailing stops
        for pos_id, ts in list(self._trailing_stops.items()):
            pos = self._position_manager.positions.get(pos_id)
            if pos is None or not pos.is_open:
                self._trailing_stops.pop(pos_id, None)
                continue

            trail_pct = ts["trail_pct"]
            peak = ts["peak_price"]

            # Update peak if price moves favorably
            if pos.side == PositionSide.LONG:
                if pos.current_price > peak:
                    ts["peak_price"] = pos.current_price
                    peak = pos.current_price
                trail_distance = peak * (trail_pct / Decimal("100"))
                stop_level = peak - trail_distance
                if pos.current_price <= stop_level:
                    self._trailing_stops.pop(pos_id, None)
                    report = self._close_position_at_price(pos, pos.current_price)
                    if report:
                        reports.append(report)
            else:
                if pos.current_price < peak:
                    ts["peak_price"] = pos.current_price
                    peak = pos.current_price
                trail_distance = peak * (trail_pct / Decimal("100"))
                stop_level = peak + trail_distance
                if pos.current_price >= stop_level:
                    self._trailing_stops.pop(pos_id, None)
                    report = self._close_position_at_price(pos, pos.current_price)
                    if report:
                        reports.append(report)

        return reports

    def _close_position_at_price(
        self,
        position: Any,
        close_price: Decimal,
    ) -> PaperExecutionReport | None:
        """Close an open position at given price, return execution report."""
        from crypto_trader.application.paper_trading.models import PaperOrder as PO

        close_side = OrderSide.SELL if position.side == PositionSide.LONG else OrderSide.BUY
        close_order = PO(
            order_id=str(ULID()),
            symbol=position.symbol,
            exchange=position.exchange,
            side=close_side,
            order_type=OrderType.MARKET,
            quantity=position.quantity,
            strategy_id=None,
        )

        report = self._execution.execute_market(close_order, close_price, None, None)
        rep = report["report"]
        trades = report["trades"]

        if trades:
            self._portfolio.apply_trades(trades)
            for trade in trades:
                self._position_manager.apply_trade(trade, None)
                self._trade_history.append(trade)
            self._emit_order_events(close_order, rep, trades)

        return rep

    # ── Position Averaging ───────────────────────────────────────

    def add_to_position(
        self,
        order: PaperOrder,
    ) -> PaperExecutionReport:
        """Add quantity to an existing position at a new price.

        Calculates new average entry price. Order must match
        direction of existing position.
        """
        pos_side = PositionSide.LONG if order.side == OrderSide.BUY else PositionSide.SHORT
        key = f"{order.exchange}:{order.symbol}:{pos_side.value}"
        pos = self._position_manager.positions.get(key)

        if pos is None or not pos.is_open:
            raise ValueError(f"No open {pos_side.value} position for {order.symbol}")

        # Simulate a trade that adds to position
        trade = PaperTrade(
            trade_id=str(ULID()),
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            price=order.price or Decimal("0"),
            quantity=order.quantity,
        )

        self._portfolio.apply_trade(trade)
        self._position_manager.apply_trade(trade, order.strategy_id)
        self._trade_history.append(trade)

        return PaperExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            status=OrderStatus.FILLED,
            filled_quantity=order.quantity,
            remaining_quantity=Decimal("0"),
            last_filled_price=order.price,
            last_filled_quantity=order.quantity,
        )

    def reduce_position(
        self,
        order: PaperOrder,
    ) -> PaperExecutionReport:
        """Reduce quantity from an existing position.

        Order side must oppose existing position direction.
        Realizes PnL on reduced portion.
        """
        # Determine which position this reduces
        reduce_side = PositionSide.SHORT if order.side == OrderSide.BUY else PositionSide.LONG
        key = f"{order.exchange}:{order.symbol}:{reduce_side.value}"
        pos = self._position_manager.positions.get(key)

        if pos is None or not pos.is_open:
            raise ValueError(f"No open {reduce_side.value} position to reduce for {order.symbol}")

        if order.quantity > pos.quantity:
            raise ValueError(
                f"Cannot reduce more than position size: have {pos.quantity}, want {order.quantity}"
            )

        trade = PaperTrade(
            trade_id=str(ULID()),
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            price=order.price or Decimal("0"),
            quantity=order.quantity,
        )

        self._portfolio.apply_trade(trade)
        self._position_manager.apply_trade(trade, order.strategy_id)
        self._trade_history.append(trade)

        return PaperExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            order_type=order.order_type,
            status=OrderStatus.FILLED,
            filled_quantity=order.quantity,
            remaining_quantity=Decimal("0"),
            last_filled_price=order.price,
            last_filled_quantity=order.quantity,
        )

    # ── Reduce-Only Orders ───────────────────────────────────────

    async def place_reduce_only_order(
        self,
        order: PaperOrder,
    ) -> PaperExecutionReport:
        """Place an order that only reduces an existing position.

        Order is rejected if position doesn't exist or
        order quantity exceeds position size.
        """
        # Determine position side that this order would reduce
        reduce_side = PositionSide.SHORT if order.side == OrderSide.BUY else PositionSide.LONG
        key = f"{order.exchange}:{order.symbol}:{reduce_side.value}"
        pos = self._position_manager.positions.get(key)

        if pos is None or not pos.is_open:
            raise OrderValidationError(
                f"No open {reduce_side.value} position to reduce"
            )

        if order.quantity > pos.quantity:
            raise OrderValidationError(
                f"Reduce-only qty {order.quantity} exceeds position size {pos.quantity}"
            )

        return await self.place_order(order)

    # ── Order Expiration ─────────────────────────────────────────

    def check_expired_orders(
        self,
        now: datetime | None = None,
    ) -> list[PaperExecutionReport]:
        """Expire orders past their expire_at time.

        Checks DAY orders (expire at end of day) and
        any orders with explicit expire_at field.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        reports: list[PaperExecutionReport] = []
        for order_id, order in list(self._active_orders.items()):
            if not order.is_open:
                continue

            should_expire = False

            # DAY orders expire at market close (simulate 24h from creation)
            if order.time_in_force == TimeInForce.DAY:
                # Treat DAY as end-of-day: expire next midnight from creation
                created = order.created_at
                next_midnight = created.replace(
                    hour=23, minute=59, second=59, microsecond=0
                )
                if now > next_midnight:
                    should_expire = True

            # IOC / FOK expire immediately if not filled
            if order.time_in_force in (TimeInForce.IOC, TimeInForce.FOK):
                if order.status in (OrderStatus.NEW, OrderStatus.PENDING):
                    should_expire = True

            if should_expire:
                self._active_orders.pop(order_id, None)

                expired_order = PaperOrder(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    exchange=order.exchange,
                    side=order.side,
                    order_type=order.order_type,
                    quantity=order.quantity,
                    price=order.price,
                    stop_price=order.stop_price,
                    time_in_force=order.time_in_force,
                    strategy_id=order.strategy_id,
                    status=OrderStatus.EXPIRED,
                    filled_quantity=order.filled_quantity,
                )
                self._filled_orders.append(expired_order)

                report = PaperExecutionReport(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    exchange=order.exchange,
                    side=order.side,
                    order_type=order.order_type,
                    status=OrderStatus.EXPIRED,
                    filled_quantity=order.filled_quantity,
                    remaining_quantity=order.remaining_quantity,
                )
                reports.append(report)

                self._events.append(
                    PaperOrderExpired(
                        order_id=order.order_id,
                        symbol=order.symbol,
                        exchange=order.exchange,
                        filled_quantity=order.filled_quantity,
                    )
                )

        return reports

    # ── Mark-to-Market PnL ───────────────────────────────────────

    def mark_to_market(
        self,
        symbol: str,
        current_price: Decimal,
    ) -> Decimal:
        """Calculate unrealized PnL at current price for open positions.

        Returns sum of unrealized PnL across all positions for symbol.
        """
        total = Decimal("0")
        for pos in self._position_manager.positions.values():
            if pos.symbol != symbol or not pos.is_open:
                continue
            if pos.side == PositionSide.LONG:
                total += (current_price - pos.entry_price) * pos.quantity
            else:
                total += (pos.entry_price - current_price) * pos.quantity
        return total

    # ── Market Tick Processing ──────────────────────────────────

    async def process_tick(
        self,
        exchange: str,
        symbol: str,
    ) -> list[PaperExecutionReport]:
        """Process a market tick — update positions and check limit/stop orders.

        Called periodically by the scheduler or signal handler.
        """
        # Get current market data
        try:
            ticker = await self.market_data.get_latest_ticker(
                exchange, symbol
            )
            if ticker is None or ticker.last_price is None:
                return []
            current_price = ticker.last_price.value
        except Exception:
            return []  # Skip tick on data error

        # Update position mark prices
        self._position_manager.update_mark_prices(
            exchange, symbol, current_price
        )

        # Check limit and stop orders for this symbol
        reports = []
        for order_id, order in list(self._active_orders.items()):
            if order.exchange != exchange or order.symbol != symbol:
                continue
            if not order.is_open:
                continue

            result = None
            try:
                if order.order_type == OrderType.LIMIT:
                    result = self._execution.execute_limit(order, current_price)
                elif order.order_type in (OrderType.STOP_LOSS, OrderType.TAKE_PROFIT):
                    result = self._execution.check_stop_order(order, current_price)
            except Exception:
                continue

            if result is None:
                continue

            report = result["report"]
            trades = result["trades"]

            if trades:
                self._portfolio.apply_trades(trades)
                for trade in trades:
                    self._position_manager.apply_trade(
                        trade, order.strategy_id
                    )
                    self._trade_history.append(trade)

                # Update order tracking
                if report.status == OrderStatus.FILLED:
                    updated = PaperOrder(
                        order_id=order.order_id,
                        symbol=order.symbol,
                        exchange=order.exchange,
                        side=order.side,
                        order_type=order.order_type,
                        quantity=order.quantity,
                        price=order.price,
                        stop_price=order.stop_price,
                        time_in_force=order.time_in_force,
                        strategy_id=order.strategy_id,
                        status=OrderStatus.FILLED,
                        filled_quantity=report.filled_quantity,
                    )
                    self._active_orders.pop(order_id, None)
                    self._filled_orders.append(updated)
                elif report.status == OrderStatus.PARTIALLY_FILLED:
                    updated = PaperOrder(
                        order_id=order.order_id,
                        symbol=order.symbol,
                        exchange=order.exchange,
                        side=order.side,
                        order_type=order.order_type,
                        quantity=order.quantity,
                        price=order.price,
                        stop_price=order.stop_price,
                        time_in_force=order.time_in_force,
                        strategy_id=order.strategy_id,
                        status=OrderStatus.PARTIALLY_FILLED,
                        filled_quantity=report.filled_quantity,
                    )
                    self._active_orders[order_id] = updated

                self._emit_order_events(order, report, trades)
                reports.append(report)

        # Track equity / wallet history after processing
        self._record_snapshot(exchange, symbol, current_price)

        return reports

    def _record_snapshot(
        self,
        exchange: str,
        symbol: str,
        current_price: Decimal,
    ) -> None:
        """Record equity and wallet snapshots for history."""
        now = datetime.now(timezone.utc).isoformat()
        equity = self._account.total_equity

        # Peak equity tracking
        if equity > self._peak_equity:
            self._peak_equity = equity

        equity_snap = {
            "timestamp": now,
            "equity": str(equity),
            "peak_equity": str(self._peak_equity),
            "drawdown_pct": str(self.drawdown_pct),
            "unrealized_pnl": str(self._position_manager.total_unrealized_pnl()),
            "realized_pnl": str(self._position_manager.total_realized_pnl()),
        }
        self._equity_history.append(equity_snap)

        wallet_snap = {
            "timestamp": now,
            "balances": {k: str(v) for k, v in self._account.balances.items()},
        }
        self._wallet_history.append(wallet_snap)

    # ── Settlement ──────────────────────────────────────────────

    def settle(self) -> PaperSettlement:
        """Produce end-of-period settlement record."""
        pnl_snap = self._portfolio.pnl_snapshot(
            self._position_manager.total_unrealized_pnl()
        )
        settlement = PaperSettlement(
            account_id=self._account.account_id,
            exchange=self._account.exchange,
            total_pnl=pnl_snap.total_pnl,
            total_commission=self._portfolio.total_commission,
            balance_snapshot={
                k: str(v) for k, v in self._account.balances.items()
            },
        )
        self._events.append(settlement)
        return settlement

    # ── Event Callbacks ─────────────────────────────────────────

    def on_event(self, event_type: str, callback: Callable) -> None:
        """Register a callback for a specific event type."""
        if event_type not in self._callbacks:
            self._callbacks[event_type] = []
        self._callbacks[event_type].append(callback)

    # ── Status ──────────────────────────────────────────────────

    def status_dict(self) -> dict[str, Any]:
        """Return engine status as a dict for monitoring."""
        return {
            "running": self._running,
            "active_orders": len(self._active_orders),
            "filled_orders": len(self._filled_orders),
            "open_positions": len(self._position_manager.open_positions),
            "account_equity": str(self._account.total_equity),
            "peak_equity": str(self._peak_equity),
            "drawdown_pct": str(self.drawdown_pct),
            "total_unrealized_pnl": str(
                self._position_manager.total_unrealized_pnl()
            ),
            "total_realized_pnl": str(
                self._position_manager.total_realized_pnl()
            ),
            "total_commission": str(self._portfolio.total_commission),
            "stop_orders": len(self._stop_orders),
            "take_profit_orders": len(self._take_profit_orders),
            "trailing_stops": len(self._trailing_stops),
            "trade_count": len(self._trade_history),
        }

    # ── Helpers ─────────────────────────────────────────────────

    async def _get_current_price(
        self,
        exchange: str,
        symbol: str,
    ) -> Decimal | None:
        """Fetch current price from MarketDataService."""
        try:
            ticker = await self.market_data.get_latest_ticker(exchange, symbol)
            if ticker and ticker.last_price:
                return ticker.last_price.value
            return None
        except Exception:
            return None
