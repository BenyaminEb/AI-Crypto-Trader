"""Tests for ExecutionSimulator — market, limit, and stop order matching."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.paper_trading.execution import (
    ExecutionSimulator,
)
from crypto_trader.application.paper_trading.models import PaperOrder
from crypto_trader.application.paper_trading.slippage import ZeroSlippageModel
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
)

from ulid import ULID


@pytest.fixture
def sim() -> ExecutionSimulator:
    return ExecutionSimulator()


@pytest.fixture
def zero_slippage_sim() -> ExecutionSimulator:
    return ExecutionSimulator(slippage_model=ZeroSlippageModel())


def market_order(side=OrderSide.BUY, qty="1.0"):
    return PaperOrder(
        order_id=str(ULID()),
        symbol="BTC/USDT",
        exchange="toobit",
        side=side,
        order_type=OrderType.MARKET,
        quantity=Decimal(qty),
    )


def limit_order(side=OrderSide.BUY, qty="1.0", price="50000"):
    return PaperOrder(
        order_id=str(ULID()),
        symbol="BTC/USDT",
        exchange="toobit",
        side=side,
        order_type=OrderType.LIMIT,
        quantity=Decimal(qty),
        price=Decimal(price),
    )


def stop_order(side=OrderSide.BUY, qty="1.0", stop_price="51000",
               order_type=OrderType.STOP_LOSS):
    kwargs = {}
    if stop_price is not None:
        kwargs["stop_price"] = Decimal(stop_price)
    return PaperOrder(
        order_id=str(ULID()),
        symbol="BTC/USDT",
        exchange="toobit",
        side=side,
        order_type=order_type,
        quantity=Decimal(qty),
        **kwargs,
    )


class TestExecuteMarket:
    def test_buy_fills_full(self, sim) -> None:
        order = market_order(OrderSide.BUY, "1.0")
        result = sim.execute_market(order, Decimal("50000"))
        report = result["report"]
        trades = result["trades"]

        assert report.status == OrderStatus.FILLED
        assert report.filled_quantity == Decimal("1.0")
        assert len(trades) == 1
        assert trades[0].price >= Decimal("50000")  # slippage adds

    def test_sell_fills_full(self, sim) -> None:
        order = market_order(OrderSide.SELL, "1.0")
        result = sim.execute_market(order, Decimal("50000"))
        report = result["report"]
        assert report.status == OrderStatus.FILLED
        assert report.filled_quantity == Decimal("1.0")

    def test_zero_slippage_exact_price(self, zero_slippage_sim) -> None:
        order = market_order(OrderSide.BUY, "1.0")
        result = zero_slippage_sim.execute_market(order, Decimal("50000"))
        trade = result["trades"][0]
        assert trade.price == Decimal("50000")

    def test_wrong_order_type_raises(self, sim) -> None:
        order = limit_order()
        with pytest.raises(ValueError, match="MARKET"):
            sim.execute_market(order, Decimal("50000"))


class TestExecuteLimit:
    def test_buy_fills_when_price_below_limit(self, sim) -> None:
        order = limit_order(OrderSide.BUY, "1.0", "50000")
        result = sim.execute_limit(order, Decimal("49000"))
        assert result["report"].status == OrderStatus.FILLED
        assert len(result["trades"]) == 1

    def test_buy_no_fill_when_price_above_limit(self, sim) -> None:
        order = limit_order(OrderSide.BUY, "1.0", "50000")
        result = sim.execute_limit(order, Decimal("51000"))
        assert result["report"].status != OrderStatus.FILLED
        assert len(result["trades"]) == 0

    def test_sell_fills_when_price_above_limit(self, sim) -> None:
        order = limit_order(OrderSide.SELL, "1.0", "50000")
        result = sim.execute_limit(order, Decimal("51000"))
        assert result["report"].status == OrderStatus.FILLED

    def test_sell_no_fill_when_price_below_limit(self, sim) -> None:
        order = limit_order(OrderSide.SELL, "1.0", "50000")
        result = sim.execute_limit(order, Decimal("49000"))
        assert len(result["trades"]) == 0

    def test_wrong_order_type_raises(self, sim) -> None:
        order = market_order()
        with pytest.raises(ValueError, match="LIMIT"):
            sim.execute_limit(order, Decimal("50000"))


class TestCheckStopOrder:
    def test_stop_loss_buy_triggers(self, sim) -> None:
        order = stop_order(OrderSide.BUY, "1.0", "51000", OrderType.STOP_LOSS)
        result = sim.check_stop_order(order, Decimal("51500"))
        assert result["report"].status == OrderStatus.FILLED
        assert len(result["trades"]) == 1

    def test_stop_loss_buy_not_triggered(self, sim) -> None:
        order = stop_order(OrderSide.BUY, "1.0", "51000", OrderType.STOP_LOSS)
        result = sim.check_stop_order(order, Decimal("50500"))
        assert len(result["trades"]) == 0

    def test_stop_loss_sell_triggers(self, sim) -> None:
        order = stop_order(OrderSide.SELL, "1.0", "49000", OrderType.STOP_LOSS)
        result = sim.check_stop_order(order, Decimal("48500"))
        assert result["report"].status == OrderStatus.FILLED

    def test_stop_loss_sell_not_triggered(self, sim) -> None:
        order = stop_order(OrderSide.SELL, "1.0", "49000", OrderType.STOP_LOSS)
        result = sim.check_stop_order(order, Decimal("49500"))
        assert len(result["trades"]) == 0

    def test_take_profit_buy_triggers(self, sim) -> None:
        order = stop_order(OrderSide.BUY, "1.0", "49000", OrderType.TAKE_PROFIT)
        result = sim.check_stop_order(order, Decimal("48500"))
        assert result["report"].status == OrderStatus.FILLED

    def test_take_profit_sell_triggers(self, sim) -> None:
        order = stop_order(OrderSide.SELL, "1.0", "51000", OrderType.TAKE_PROFIT)
        result = sim.check_stop_order(order, Decimal("51500"))
        assert result["report"].status == OrderStatus.FILLED

    def test_no_stop_price_raises(self, sim) -> None:
        order = stop_order(OrderSide.BUY, "1.0", None, OrderType.STOP_LOSS)
        with pytest.raises(ValueError, match="no stop_price"):
            sim.check_stop_order(order, Decimal("50000"))
