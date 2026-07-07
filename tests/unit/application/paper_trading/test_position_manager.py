"""Tests for PaperPositionManager — position lifecycle."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.paper_trading.events import (
    PaperPositionClosed,
)
from crypto_trader.application.paper_trading.models import PaperTrade
from crypto_trader.application.paper_trading.position_manager import (
    PaperPosition,
    PaperPositionManager,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    PositionSide,
    PositionStatus,
)


@pytest.fixture
def mgr() -> PaperPositionManager:
    return PaperPositionManager()


def buy_trade(qty="1.0", price="50000"):
    return PaperTrade(
        trade_id="t1", order_id="o1",
        symbol="BTC/USDT", exchange="toobit",
        side=OrderSide.BUY,
        price=Decimal(price), quantity=Decimal(qty),
    )


def sell_trade(qty="1.0", price="55000"):
    return PaperTrade(
        trade_id="t2", order_id="o2",
        symbol="BTC/USDT", exchange="toobit",
        side=OrderSide.SELL,
        price=Decimal(price), quantity=Decimal(qty),
    )


class TestPaperPosition:
    def test_long_pnl_percent_positive(self) -> None:
        pos = PaperPosition(
            position_id="p1", symbol="BTC/USDT", exchange="toobit",
            side=PositionSide.LONG, quantity=Decimal("1.0"),
            entry_price=Decimal("50000"), current_price=Decimal("55000"),
            unrealized_pnl=Decimal("5000"),
        )
        assert pos.pnl_percent == Decimal("10.0")

    def test_short_pnl_percent(self) -> None:
        pos = PaperPosition(
            position_id="p1", symbol="BTC/USDT", exchange="toobit",
            side=PositionSide.SHORT, quantity=Decimal("1.0"),
            entry_price=Decimal("50000"), current_price=Decimal("45000"),
            unrealized_pnl=Decimal("5000"),
        )
        assert pos.pnl_percent == Decimal("10.0")

    def test_update_mark_price_long(self) -> None:
        pos = PaperPosition(
            position_id="p1", symbol="BTC/USDT", exchange="toobit",
            side=PositionSide.LONG, quantity=Decimal("2.0"),
            entry_price=Decimal("50000"), current_price=Decimal("50000"),
        )
        pos.update_mark_price(Decimal("55000"))
        assert pos.unrealized_pnl == Decimal("10000")  # 5000 * 2

    def test_update_mark_price_short(self) -> None:
        pos = PaperPosition(
            position_id="p1", symbol="BTC/USDT", exchange="toobit",
            side=PositionSide.SHORT, quantity=Decimal("1.0"),
            entry_price=Decimal("50000"), current_price=Decimal("50000"),
        )
        pos.update_mark_price(Decimal("45000"))
        assert pos.unrealized_pnl == Decimal("5000")

    def test_is_open(self) -> None:
        pos = PaperPosition(
            position_id="p1", symbol="BTC/USDT", exchange="toobit",
            side=PositionSide.LONG, quantity=Decimal("1.0"),
            entry_price=Decimal("50000"), current_price=Decimal("50000"),
        )
        assert pos.is_open is True
        pos.status = PositionStatus.CLOSED
        assert pos.is_open is False

    def test_to_dict(self) -> None:
        pos = PaperPosition(
            position_id="p1", symbol="BTC/USDT", exchange="toobit",
            side=PositionSide.LONG, quantity=Decimal("1.0"),
            entry_price=Decimal("50000"), current_price=Decimal("55000"),
        )
        d = pos.to_dict()
        assert d["side"] == "LONG"
        assert d["unrealized_pnl"] == "0"


class TestPaperPositionManager:
    def test_open_long_on_buy(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        positions = mgr.open_positions
        assert len(positions) == 1
        assert positions[0].side == PositionSide.LONG
        assert positions[0].quantity == Decimal("1.0")

    def test_open_short_on_sell(self, mgr) -> None:
        mgr.apply_trade(sell_trade("1.0", "50000"))
        positions = mgr.open_positions
        assert len(positions) == 1
        assert positions[0].side == PositionSide.SHORT

    def test_accumulate_same_direction(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        mgr.apply_trade(buy_trade("1.0", "51000"))
        pos = mgr.open_positions[0]
        assert pos.quantity == Decimal("2.0")
        assert pos.entry_price == Decimal("50500")  # weighted avg

    def test_close_with_opposite_trade(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        assert len(mgr.open_positions) == 1
        mgr.apply_trade(sell_trade("1.0", "55000"))
        assert len(mgr.open_positions) == 0
        assert len(mgr.closed_positions) == 1

    def test_partial_reduce(self, mgr) -> None:
        mgr.apply_trade(buy_trade("2.0", "50000"))
        mgr.apply_trade(sell_trade("1.0", "55000"))
        pos = mgr.open_positions[0]
        assert pos.quantity == Decimal("1.0")
        assert pos.realized_pnl == Decimal("5000")  # 1.0 * (55000 - 50000)

    def test_update_mark_prices(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        mgr.update_mark_prices("toobit", "BTC/USDT", Decimal("55000"))
        pos = mgr.open_positions[0]
        assert pos.current_price == Decimal("55000")
        assert pos.unrealized_pnl == Decimal("5000")

    def test_pnl_totals(self, mgr) -> None:
        mgr.apply_trade(buy_trade("2.0", "50000"))
        mgr.apply_trade(sell_trade("1.0", "55000"))
        assert mgr.total_realized_pnl() == Decimal("5000")
        mgr.update_mark_prices("toobit", "BTC/USDT", Decimal("56000"))
        assert mgr.total_unrealized_pnl() == Decimal("6000")  # 1.0 * (56000-50000)

    def test_get_position(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        pos = mgr.get_position("toobit", "BTC/USDT", PositionSide.LONG)
        assert pos is not None
        assert pos.side == PositionSide.LONG

    def test_get_position_none(self, mgr) -> None:
        pos = mgr.get_position("toobit", "BTC/USDT", PositionSide.LONG)
        assert pos is None

    def test_clear(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        mgr.clear()
        assert len(mgr.open_positions) == 0

    def test_events_on_open(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        events = mgr.events
        assert len(events) == 1
        assert events[0].entry_price == Decimal("50000")

    def test_events_on_close(self, mgr) -> None:
        mgr.apply_trade(buy_trade("1.0", "50000"))
        mgr.events  # drain
        mgr.apply_trade(sell_trade("1.0", "55000"))
        events = mgr.events
        assert len(events) == 1
        assert isinstance(events[0], PaperPositionClosed)
        assert events[0].realized_pnl == Decimal("5000")
