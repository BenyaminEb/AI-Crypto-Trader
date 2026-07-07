"""Tests for paper trading events."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.paper_trading.events import (
    PaperOrderCancelled,
    PaperOrderExpired,
    PaperOrderFilled,
    PaperOrderPlaced,
    PaperOrderRejected,
    PaperPositionClosed,
    PaperPositionOpened,
    PaperSettlement,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderType,
    PositionSide,
)


class TestPaperOrderPlaced:
    def test_create(self) -> None:
        evt = PaperOrderPlaced(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        assert evt.order_id == "o1"
        assert evt.side == OrderSide.BUY


class TestPaperOrderFilled:
    def test_create(self) -> None:
        evt = PaperOrderFilled(
            order_id="o1",
            trade_id="t1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            fill_price=Decimal("50000"),
            fill_quantity=Decimal("1.0"),
            remaining_quantity=Decimal("0"),
        )
        assert evt.trade_id == "t1"
        assert evt.fill_price == Decimal("50000")


class TestPaperOrderCancelled:
    def test_create(self) -> None:
        evt = PaperOrderCancelled(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            cancelled_quantity=Decimal("1.0"),
            reason="User requested",
        )
        assert evt.reason == "User requested"


class TestPaperOrderRejected:
    def test_create(self) -> None:
        evt = PaperOrderRejected(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            reason="Insufficient balance",
        )
        assert evt.reason == "Insufficient balance"


class TestPaperOrderExpired:
    def test_create(self) -> None:
        evt = PaperOrderExpired(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            filled_quantity=Decimal("0"),
        )
        assert evt.filled_quantity == Decimal("0")


class TestPaperPositionOpened:
    def test_create(self) -> None:
        evt = PaperPositionOpened(
            position_id="p1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=PositionSide.LONG,
            quantity=Decimal("1.0"),
            entry_price=Decimal("50000"),
        )
        assert evt.side == PositionSide.LONG


class TestPaperPositionClosed:
    def test_create(self) -> None:
        evt = PaperPositionClosed(
            position_id="p1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=PositionSide.LONG,
            close_price=Decimal("55000"),
            realized_pnl=Decimal("5000"),
        )
        assert evt.realized_pnl == Decimal("5000")


class TestPaperSettlement:
    def test_create(self) -> None:
        evt = PaperSettlement(
            account_id="a1",
            exchange="paper",
            total_pnl=Decimal("5000"),
            total_commission=Decimal("50"),
            balance_snapshot={"USDT": "105000"},
        )
        assert evt.total_pnl == Decimal("5000")
