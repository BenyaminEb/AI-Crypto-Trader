"""Tests for OrderSimulator validation."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperOrder,
)
from crypto_trader.application.paper_trading.order_simulator import (
    OrderSimulator,
    OrderValidationError,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderType,
    TimeInForce,
)

from ulid import ULID


@pytest.fixture
def simulator() -> OrderSimulator:
    return OrderSimulator()


@pytest.fixture
def account() -> PaperAccount:
    acc = PaperAccount(account_id="a1", exchange="paper")
    acc.credit("BTC", Decimal("10"))  # Seed BTC for sells
    return acc


def make_order(
    side: OrderSide = OrderSide.BUY,
    order_type: OrderType = OrderType.LIMIT,
    quantity: str = "1.0",
    price: str | None = "50000",
    **kwargs,
) -> PaperOrder:
    return PaperOrder(
        order_id=str(ULID()),
        symbol="BTC/USDT",
        exchange="toobit",
        side=side,
        order_type=order_type,
        quantity=Decimal(quantity),
        price=Decimal(price) if price else None,
        **kwargs,
    )


class TestValidateBasic:
    def test_empty_symbol(self, simulator, account) -> None:
        order = PaperOrder(
            order_id="o1", symbol="", exchange="toobit",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            quantity=Decimal("1"),
        )
        with pytest.raises(OrderValidationError, match="Symbol"):
            simulator.validate(order, account, Decimal("50000"))

    def test_empty_exchange(self, simulator, account) -> None:
        order = PaperOrder(
            order_id="o1", symbol="BTC/USDT", exchange="",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            quantity=Decimal("1"),
        )
        with pytest.raises(OrderValidationError, match="Exchange"):
            simulator.validate(order, account, Decimal("50000"))


class TestValidateQuantity:
    def test_zero_quantity(self, simulator, account) -> None:
        order = make_order(quantity="0")
        with pytest.raises(OrderValidationError, match="positive"):
            simulator.validate(order, account)

    def test_negative_quantity(self, simulator, account) -> None:
        order = make_order(quantity="-1")
        with pytest.raises(OrderValidationError, match="positive"):
            simulator.validate(order, account)


class TestValidatePrice:
    def test_limit_no_price(self, simulator, account) -> None:
        order = make_order(order_type=OrderType.LIMIT, price=None)
        with pytest.raises(OrderValidationError, match="positive price"):
            simulator.validate(order, account)

    def test_stop_no_stop_price(self, simulator, account) -> None:
        order = make_order(order_type=OrderType.STOP_LOSS, price="50000", stop_price=None)
        with pytest.raises(OrderValidationError, match="stop price"):
            simulator.validate(order, account)

    def test_market_no_current_price(self, simulator, account) -> None:
        order = make_order(order_type=OrderType.MARKET, price=None)
        with pytest.raises(OrderValidationError, match="current price"):
            simulator.validate(order, account, current_price=None)


class TestValidateBalance:
    def test_buy_sufficient(self, simulator, account) -> None:
        order = make_order(side=OrderSide.BUY, quantity="1", price="50000")
        simulator.validate(order, account)  # Should not raise

    def test_buy_insufficient(self, simulator, account) -> None:
        order = make_order(side=OrderSide.BUY, quantity="3", price="50000")
        with pytest.raises(OrderValidationError, match="Insufficient"):
            simulator.validate(order, account)

    def test_sell_sufficient(self, simulator, account) -> None:
        order = make_order(side=OrderSide.SELL, quantity="5", price="50000")
        simulator.validate(order, account)

    def test_sell_insufficient(self, simulator, account) -> None:
        order = make_order(side=OrderSide.SELL, quantity="15", price="50000")
        with pytest.raises(OrderValidationError, match="Insufficient"):
            simulator.validate(order, account)


class TestCreateOrders:
    def test_create_market(self, simulator) -> None:
        order = simulator.create_market_order(
            "BTC/USDT", "toobit", OrderSide.BUY, Decimal("1.0")
        )
        assert order.order_type == OrderType.MARKET
        assert order.time_in_force == TimeInForce.IOC

    def test_create_limit(self, simulator) -> None:
        order = simulator.create_limit_order(
            "BTC/USDT", "toobit", OrderSide.BUY,
            Decimal("1.0"), Decimal("50000"),
        )
        assert order.order_type == OrderType.LIMIT
        assert order.time_in_force == TimeInForce.GTC
        assert order.price == Decimal("50000")
