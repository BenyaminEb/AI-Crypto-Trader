"""Tests for PaperTradingEngine — full orchestration flow."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, PropertyMock

from ulid import ULID


def make_ticker(price: str) -> MagicMock:
    """Create mock ticker returning Decimal for last_price.value."""
    ticker = MagicMock()
    lp = MagicMock()
    lp.value = Decimal(price)
    type(ticker).last_price = PropertyMock(return_value=lp)
    return ticker

import pytest

from crypto_trader.application.paper_trading.engine import (
    PaperTradingEngine,
)
from crypto_trader.application.paper_trading.events import (
    PaperOrderCancelled,
    PaperOrderFilled,
    PaperOrderPlaced,
)
from crypto_trader.application.paper_trading.commission import (
    ZeroFeeModel,
)
from crypto_trader.application.paper_trading.execution import (
    ExecutionSimulator,
)
from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperOrder,
)
from crypto_trader.application.paper_trading.order_simulator import (
    OrderValidationError,
)
from crypto_trader.application.paper_trading.slippage import (
    ZeroSlippageModel,
)
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderStatus,
    OrderType,
)


@pytest.fixture
def mock_market_data() -> MagicMock:
    md = MagicMock()
    md.get_latest_ticker = AsyncMock()
    md.get_market_snapshot = AsyncMock()
    return md


@pytest.fixture
def account() -> PaperAccount:
    return PaperAccount(
        account_id="a1",
        exchange="paper",
        initial_capital=Decimal("100000"),
    )


@pytest.fixture
def engine(mock_market_data, account) -> PaperTradingEngine:
    eng = PaperTradingEngine(
        market_data=mock_market_data,
        account=account,
        execution_simulator=ExecutionSimulator(
            slippage_model=ZeroSlippageModel(),
            fee_model=ZeroFeeModel(),
        ),
    )
    return eng


def market_order(side=OrderSide.BUY, qty="1.0", **kw):
    return PaperOrder(
        order_id="o1",
        symbol="BTC/USDT",
        exchange="toobit",
        side=side,
        order_type=OrderType.MARKET,
        quantity=Decimal(qty),
        **kw,
    )


def limit_order(side=OrderSide.BUY, qty="1.0", price="50000",
                order_id=None, **kw):
    return PaperOrder(
        order_id=order_id or str(ULID()),
        symbol="BTC/USDT",
        exchange="toobit",
        side=side,
        order_type=OrderType.LIMIT,
        quantity=Decimal(qty),
        price=Decimal(price),
        **kw,
    )


class TestPlaceMarketOrder:
    @pytest.mark.asyncio
    async def test_buy_market_fills(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = market_order(OrderSide.BUY)
        report = await engine.place_order(order)

        assert report.status == OrderStatus.FILLED
        assert report.filled_quantity == Decimal("1.0")
        assert engine.account.free_balance("BTC") == Decimal("1.0")
        assert engine.account.free_balance("USDT") == Decimal("50000")

    @pytest.mark.asyncio
    async def test_sell_market_fills(self, engine, mock_market_data) -> None:
        engine.account.credit("BTC", Decimal("1.0"))
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = market_order(OrderSide.SELL, qty="1.0")
        report = await engine.place_order(order)

        assert report.status == OrderStatus.FILLED
        assert engine.account.free_balance("USDT") == Decimal("150000")

    @pytest.mark.asyncio
    async def test_insufficient_balance_rejected(
        self, engine, mock_market_data
    ) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = market_order(OrderSide.BUY, qty="3.0")
        with pytest.raises(OrderValidationError, match="Insufficient"):
            await engine.place_order(order)

    @pytest.mark.asyncio
    async def test_no_market_data_rejected(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = None

        order = market_order(OrderSide.BUY)
        with pytest.raises(OrderValidationError, match="current price"):
            await engine.place_order(order)


class TestPlaceLimitOrder:
    @pytest.mark.asyncio
    async def test_limit_order_not_filled_immediately(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        # BUY limit at 49000 with current 50000 — won't fill (current > limit)
        order = PaperOrder(
            order_id="o2", symbol="BTC/USDT", exchange="toobit",
            side=OrderSide.BUY, order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"), price=Decimal("49000"),
        )
        report = await engine.place_order(order)

        assert report.status == OrderStatus.PENDING
        assert len(engine.active_orders) == 1


class TestCancelOrder:
    @pytest.mark.asyncio
    async def test_cancel_active_order(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        # Place a limit order that won't fill
        order = limit_order(OrderSide.BUY, qty="1.0", price="49000")
        await engine.place_order(order)
        order_id = list(engine.active_orders.keys())[0]

        report = await engine.cancel_order(order_id)
        assert report is not None
        assert report.status == OrderStatus.CANCELLED
        assert len(engine.active_orders) == 0

    @pytest.mark.asyncio
    async def test_cancel_nonexistent(self, engine) -> None:
        report = await engine.cancel_order("nonexistent")
        assert report is None


class TestCancelAll:
    @pytest.mark.asyncio
    async def test_cancel_all(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        o1 = limit_order(OrderSide.BUY, qty="1.0", price="49000")
        o2 = limit_order(OrderSide.BUY, qty="2.0", price="48000")
        await engine.place_order(o1)
        await engine.place_order(o2)

        reports = await engine.cancel_all_orders()
        assert len(reports) == 2
        assert len(engine.active_orders) == 0


class TestModifyOrder:
    @pytest.mark.asyncio
    async def test_modify_replaces_order(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = limit_order(OrderSide.BUY, qty="1.0", price="49000")
        await engine.place_order(order)
        order_id = list(engine.active_orders.keys())[0]

        report = await engine.modify_order(order_id, quantity=Decimal("2.0"))
        assert report is not None


class TestProcessTick:
    @pytest.mark.asyncio
    async def test_tick_fills_limit_order(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        # BUY limit at 49000 (below current) — won't fill immediately
        order = limit_order(OrderSide.BUY, qty="1.0", price="49000")
        await engine.place_order(order)
        assert len(engine.active_orders) == 1

        # Now tick with price dropping to 48500 (below limit) — limit fills
        mock_market_data.get_latest_ticker.return_value = make_ticker("48500")

        reports = await engine.process_tick("toobit", "BTC/USDT")
        assert len(reports) == 1
        assert reports[0].status == OrderStatus.FILLED
        assert len(engine.active_orders) == 0

    @pytest.mark.asyncio
    async def test_tick_no_data_skips(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = None
        reports = await engine.process_tick("toobit", "BTC/USDT")
        assert reports == []

    @pytest.mark.asyncio
    async def test_tick_updates_position_mark(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        # Buy market
        order = market_order(OrderSide.BUY, qty="1.0")
        await engine.place_order(order)

        # Tick with new price
        mock_market_data.get_latest_ticker.return_value = make_ticker("55000")

        await engine.process_tick("toobit", "BTC/USDT")
        pos = engine.position_manager.open_positions[0]
        assert pos.current_price == Decimal("55000")


class TestSettle:
    def test_settle_returns_snapshot(self, engine) -> None:
        settlement = engine.settle()
        assert settlement.account_id == "a1"
        assert "USDT" in settlement.balance_snapshot


class TestLifecycle:
    @pytest.mark.asyncio
    async def test_start_stop(self, engine) -> None:
        assert engine.is_running is True
        engine.stop()
        assert engine.is_running is False
        with pytest.raises(RuntimeError, match="stopped"):
            await engine.place_order(market_order())

    @pytest.mark.asyncio
    async def test_reset(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        await engine.place_order(market_order(OrderSide.BUY))
        assert len(engine.filled_orders) == 1

        engine.reset()
        assert len(engine.filled_orders) == 0
        assert len(engine.active_orders) == 0
        assert engine.account.total_equity == Decimal("100000")


class TestEvents:
    @pytest.mark.asyncio
    async def test_place_order_emits_events(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = market_order(OrderSide.BUY)
        await engine.place_order(order)

        events = engine.events
        assert any(isinstance(e, PaperOrderPlaced) for e in events)
        assert any(isinstance(e, PaperOrderFilled) for e in events)

    @pytest.mark.asyncio
    async def test_cancel_emits_event(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = limit_order(OrderSide.BUY, qty="1.0", price="49000")
        await engine.place_order(order)
        engine.events  # drain
        order_id = list(engine.active_orders.keys())[0]

        await engine.cancel_order(order_id)
        events = engine.events
        assert any(isinstance(e, PaperOrderCancelled) for e in events)


class TestStatusDict:
    @pytest.mark.asyncio
    async def test_status_after_trade(self, engine, mock_market_data) -> None:
        mock_market_data.get_latest_ticker.return_value = make_ticker("50000")

        order = market_order(OrderSide.BUY, qty="1.0")
        await engine.place_order(order)

        status = engine.status_dict()
        assert status["running"] is True
        assert status["filled_orders"] == 1
        assert status["open_positions"] == 1
