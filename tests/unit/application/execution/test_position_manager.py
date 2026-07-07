"""Tests for PositionManager."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.execution.base import PositionRecord
from crypto_trader.application.execution.position_manager import (
    PositionManager,
)
from crypto_trader.domain.trading.value_objects import (
    PositionSide,
    PositionStatus,
)


class TestPositionManager:
    def test_open_position_stores_and_returns(self) -> None:
        mgr = PositionManager()
        pos = mgr.open_position(
            symbol="BTC/USDT",
            exchange="binance",
            side=PositionSide.LONG,
            quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        assert pos.symbol == "BTC/USDT"
        assert pos.quantity == Decimal("0.5")
        assert pos.status == PositionStatus.OPEN
        assert pos.close_time is None
        assert pos.position_id is not None

    def test_get_position_returns_correct(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        pos = mgr.get_position("BTC/USDT", "binance")
        assert pos is not None
        assert pos.side == PositionSide.LONG

    def test_get_position_nonexistent(self) -> None:
        mgr = PositionManager()
        assert mgr.get_position("NONEXISTENT", "binance") is None

    def test_get_open_positions_filters_closed(self) -> None:
        mgr = PositionManager()
        pos1 = mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        mgr.open_position(
            symbol="ETH/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("10"),
            price=Decimal("3000"),
        )
        # Close ETH position
        mgr.close_position("ETH/USDT", "binance", PositionSide.LONG, price=Decimal("3100"))

        open_positions = mgr.get_all_positions()
        assert len(open_positions) == 1
        assert open_positions[0].symbol == "BTC/USDT"

    def test_close_position_sets_close_time_and_status(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        closed = mgr.close_position("BTC/USDT", "binance", PositionSide.LONG, price=Decimal("51000"))
        assert closed.status == PositionStatus.CLOSED
        assert closed.close_time is not None
        assert closed.realized_pnl > Decimal("0")

        # No longer in open positions
        assert mgr.get_position("BTC/USDT", "binance") is None

    def test_close_position_raises_if_not_open(self) -> None:
        mgr = PositionManager()
        with pytest.raises(KeyError):
            mgr.close_position("BTC/USDT", "binance", PositionSide.LONG, price=Decimal("50000"))

    def test_get_positions_by_symbol(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        mgr.open_position(
            symbol="ETH/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("10"),
            price=Decimal("3000"),
        )
        # get_position returns one (prefers LONG)
        pos = mgr.get_position("BTC/USDT", "binance")
        assert pos is not None
        assert pos.symbol == "BTC/USDT"

    def test_update_position_modifies_values(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        # Reduce the position
        reduced = mgr.reduce_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG,
            reduce_qty=Decimal("0.2"),
            price=Decimal("51000"),
        )
        assert reduced.quantity == Decimal("0.3")
        assert reduced.realized_pnl > Decimal("0")

    def test_reduce_position_raises_on_excessive(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        with pytest.raises(ValueError, match="Cannot reduce"):
            mgr.reduce_position(
                symbol="BTC/USDT", exchange="binance",
                side=PositionSide.LONG,
                reduce_qty=Decimal("1.0"),
                price=Decimal("51000"),
            )

    def test_reduce_position_closes_when_zero(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        reduced = mgr.reduce_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG,
            reduce_qty=Decimal("0.5"),
            price=Decimal("51000"),
        )
        assert reduced.status == PositionStatus.CLOSED
        assert mgr.get_position("BTC/USDT", "binance") is None

    def test_get_all_positions_returns_all(self) -> None:
        mgr = PositionManager()
        assert len(mgr.get_all_positions()) == 0
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        assert len(mgr.get_all_positions()) == 1

    def test_get_closed_positions(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        mgr.close_position("BTC/USDT", "binance", PositionSide.LONG, price=Decimal("51000"))
        closed = mgr.get_closed_positions()
        assert len(closed) == 1
        assert closed[0].status == PositionStatus.CLOSED

    def test_get_position_count(self) -> None:
        mgr = PositionManager()
        assert mgr.get_position_count() == 0
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        assert mgr.get_position_count() == 1

    def test_clear_resets_state(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        mgr.clear()
        assert mgr.get_position_count() == 0
        assert mgr.get_all_positions() == ()
        assert mgr.get_closed_positions() == ()

    def test_get_position_for_side(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.LONG, quantity=Decimal("0.5"),
            price=Decimal("50000"),
        )
        pos = mgr.get_position_for_side("BTC/USDT", "binance", PositionSide.LONG)
        assert pos is not None
        assert pos.side == PositionSide.LONG

        short = mgr.get_position_for_side("BTC/USDT", "binance", PositionSide.SHORT)
        assert short is None

    def test_reduce_position_raises_key_error(self) -> None:
        mgr = PositionManager()
        with pytest.raises(KeyError):
            mgr.reduce_position(
                symbol="NONEXISTENT", exchange="binance",
                side=PositionSide.LONG,
                reduce_qty=Decimal("0.1"),
                price=Decimal("50000"),
            )

    def test_short_position_pnl_on_close(self) -> None:
        mgr = PositionManager()
        mgr.open_position(
            symbol="BTC/USDT", exchange="binance",
            side=PositionSide.SHORT, quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        # Price went down — profit for short
        closed = mgr.close_position("BTC/USDT", "binance", PositionSide.SHORT, price=Decimal("48000"))
        assert closed.realized_pnl > Decimal("0")
