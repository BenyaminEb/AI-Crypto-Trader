"""Tests for paper trading data models."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperExecutionReport,
    PaperOrder,
    PaperTrade,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)


class TestPaperOrder:
    def test_default_state(self) -> None:
        order = PaperOrder(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("50000"),
        )
        assert order.status == OrderStatus.PENDING
        assert order.filled_quantity == Decimal("0")
        assert order.remaining_quantity == Decimal("1.0")
        assert order.is_open is True
        assert order.is_finalized is False

    def test_partially_filled_state(self) -> None:
        order = PaperOrder(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("2.0"),
            price=Decimal("50000"),
            status=OrderStatus.PARTIALLY_FILLED,
            filled_quantity=Decimal("0.5"),
        )
        assert order.is_open is True
        assert order.remaining_quantity == Decimal("1.5")

    def test_finalized_state(self) -> None:
        order = PaperOrder(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal("1.0"),
            status=OrderStatus.FILLED,
            filled_quantity=Decimal("1.0"),
        )
        assert order.is_open is False
        assert order.is_finalized is True


class TestPaperTrade:
    def test_value_property(self) -> None:
        trade = PaperTrade(
            trade_id="t1",
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            price=Decimal("50000"),
            quantity=Decimal("2.0"),
        )
        assert trade.value == Decimal("100000")

    def test_with_commission(self) -> None:
        trade = PaperTrade(
            trade_id="t1",
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            price=Decimal("50000"),
            quantity=Decimal("1.0"),
            commission=Decimal("50"),
            commission_asset="USDT",
        )
        assert trade.commission == Decimal("50")


class TestPaperExecutionReport:
    def test_defaults(self) -> None:
        report = PaperExecutionReport(
            order_id="o1",
            symbol="BTC/USDT",
            exchange="toobit",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            status=OrderStatus.FILLED,
            filled_quantity=Decimal("1.0"),
            remaining_quantity=Decimal("0"),
        )
        assert report.cumulative_commission == Decimal("0")
        assert report.reject_reason is None


class TestPaperAccount:
    def test_initial_balance(self) -> None:
        acc = PaperAccount(account_id="a1", exchange="paper")
        assert acc.free_balance() == Decimal("100000")
        assert acc.total_equity == Decimal("100000")

    def test_custom_initial_capital(self) -> None:
        acc = PaperAccount(
            account_id="a1",
            exchange="paper",
            initial_capital=Decimal("50000"),
        )
        assert acc.free_balance() == Decimal("50000")

    def test_sufficient_balance(self) -> None:
        acc = PaperAccount(account_id="a1", exchange="paper")
        assert acc.has_sufficient_balance("USDT", Decimal("50000"))
        assert not acc.has_sufficient_balance("USDT", Decimal("200000"))

    def test_debit_success(self) -> None:
        acc = PaperAccount(account_id="a1", exchange="paper")
        acc.debit("USDT", Decimal("40000"))
        assert acc.free_balance() == Decimal("60000")

    def test_debit_insufficient(self) -> None:
        acc = PaperAccount(account_id="a1", exchange="paper")
        with pytest.raises(ValueError, match="Insufficient"):
            acc.debit("USDT", Decimal("200000"))

    def test_credit(self) -> None:
        acc = PaperAccount(account_id="a1", exchange="paper")
        acc.credit("USDT", Decimal("50000"))
        assert acc.free_balance() == Decimal("150000")

    def test_to_dict(self) -> None:
        acc = PaperAccount(account_id="a1", exchange="paper")
        d = acc.to_dict()
        assert d["account_id"] == "a1"
        assert "USDT" in d["balances"]
