"""Tests for trading domain entities."""

from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.domain.trading.entities import Order, Position, Strategy, Trade
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    PositionStatus,
    StrategyType,
    TimeInForce,
)


class TestOrder:
    """Tests for Order aggregate root."""

    def test_creation(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            price=Decimal("50000"),
        )
        assert order.symbol == "BTC/USDT"
        assert order.status == OrderStatus.PENDING
        assert order.filled_quantity == Decimal("0")
        assert order.remaining_quantity == Decimal("0.01")

    def test_fill_partial(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        order.fill(Decimal("0.5"))
        assert order.filled_quantity == Decimal("0.5")
        assert order.remaining_quantity == Decimal("0.5")
        assert order.status == OrderStatus.PARTIALLY_FILLED

    def test_fill_complete(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        order.fill(Decimal("1.0"))
        assert order.status == OrderStatus.FILLED

    def test_cancel(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        order.set_exchange_id("EX-123")
        order.cancel("User requested")
        assert order.status == OrderStatus.CANCELLED

    def test_cancel_finalized_order_raises(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        order.fill(Decimal("1.0"))
        with pytest.raises(ValueError, match="Cannot cancel"):
            order.cancel()

    def test_reject(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        order.reject("Insufficient funds")
        assert order.status == OrderStatus.REJECTED

    def test_set_exchange_id(self) -> None:
        order = Order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
        )
        order.set_exchange_id("BINANCE-ORDER-123")
        assert order.exchange_order_id == "BINANCE-ORDER-123"
        assert order.status == OrderStatus.NEW


class TestPosition:
    """Tests for Position entity."""

    def test_creation(self) -> None:
        pos = Position(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=PositionSide.LONG,
            quantity=Decimal("1.0"),
            entry_price=Decimal("50000"),
        )
        assert pos.status == PositionStatus.OPEN
        assert pos.unrealized_pnl == Decimal("0")

    def test_update_price_long(self) -> None:
        pos = Position(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=PositionSide.LONG,
            quantity=Decimal("1.0"),
            entry_price=Decimal("50000"),
        )
        pos.update_price(Decimal("51000"))
        assert pos.unrealized_pnl == Decimal("1000")

    def test_update_price_short(self) -> None:
        pos = Position(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=PositionSide.SHORT,
            quantity=Decimal("1.0"),
            entry_price=Decimal("50000"),
        )
        pos.update_price(Decimal("49000"))
        assert pos.unrealized_pnl == Decimal("1000")

    def test_close_long(self) -> None:
        pos = Position(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=PositionSide.LONG,
            quantity=Decimal("1.0"),
            entry_price=Decimal("50000"),
        )
        pos.close(Decimal("52000"))
        assert pos.realized_pnl == Decimal("2000")
        assert pos.status == PositionStatus.CLOSED

    def test_is_open_property(self) -> None:
        pos = Position(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=PositionSide.LONG,
            quantity=Decimal("1.0"),
            entry_price=Decimal("50000"),
        )
        assert pos.is_open
        pos.close(Decimal("51000"))
        assert not pos.is_open


class TestStrategy:
    """Tests for Strategy entity."""

    def test_creation(self) -> None:
        strategy = Strategy(
            name="Test Strategy",
            strategy_type=StrategyType.MOMENTUM,
            symbols=["BTC/USDT"],
            exchange="BINANCE",
        )
        assert strategy.status.value == "DRAFT"
        assert strategy.win_rate == 0.0

    def test_lifecycle(self) -> None:
        strategy = Strategy(
            name="Test Strategy",
            strategy_type=StrategyType.MOMENTUM,
            symbols=["BTC/USDT"],
            exchange="BINANCE",
        )
        strategy.start()
        assert strategy.status.value == "ACTIVE"

        strategy.pause()
        assert strategy.status.value == "PAUSED"

        strategy.start()
        strategy.stop()
        assert strategy.status.value == "STOPPED"

    def test_record_trade(self) -> None:
        strategy = Strategy(
            name="Test Strategy",
            strategy_type=StrategyType.MOMENTUM,
            symbols=["BTC/USDT"],
            exchange="BINANCE",
        )
        strategy.record_trade(Decimal("100"), won=True)
        strategy.record_trade(Decimal("-50"), won=False)
        strategy.record_trade(Decimal("25"), won=True)

        assert strategy.total_trades == 3
        assert strategy.winning_trades == 2
        assert strategy.win_rate == pytest.approx(66.666, rel=0.1)


class TestTrade:
    """Tests for Trade value object."""

    def test_creation(self) -> None:
        trade = Trade(
            order_id="order-1",
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            price=Decimal("50000"),
            quantity=Decimal("0.5"),
        )
        assert trade.symbol == "BTC/USDT"
        assert trade.value == Decimal("25000")
