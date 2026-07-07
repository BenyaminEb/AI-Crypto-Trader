"""Tests for PortfolioTracker — balance updates, trade tracking, P&L."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperTrade,
)
from crypto_trader.application.paper_trading.portfolio import (
    PnLSnapshot,
    PortfolioTracker,
)
from crypto_trader.domain.trading.value_objects import OrderSide


@pytest.fixture
def account() -> PaperAccount:
    return PaperAccount(account_id="a1", exchange="paper")


@pytest.fixture
def tracker(account) -> PortfolioTracker:
    return PortfolioTracker(account)


def buy_trade(qty="1.0", price="50000", comm="0"):
    return PaperTrade(
        trade_id="t1",
        order_id="o1",
        symbol="BTC/USDT",
        exchange="toobit",
        side=OrderSide.BUY,
        price=Decimal(price),
        quantity=Decimal(qty),
        commission=Decimal(comm),
    )


def sell_trade(qty="1.0", price="55000", comm="0"):
    return PaperTrade(
        trade_id="t2",
        order_id="o2",
        symbol="BTC/USDT",
        exchange="toobit",
        side=OrderSide.SELL,
        price=Decimal(price),
        quantity=Decimal(qty),
        commission=Decimal(comm),
    )


class TestApplyTrade:
    def test_buy_deducts_quote_credits_base(self, tracker) -> None:
        tracker.apply_trade(buy_trade("1.0", "50000"))
        assert tracker.account.free_balance("USDT") == Decimal("50000")
        assert tracker.account.free_balance("BTC") == Decimal("1.0")

    def test_sell_credits_quote_deducts_base(self, tracker) -> None:
        tracker.account.credit("BTC", Decimal("1.0"))
        tracker.apply_trade(sell_trade("1.0", "55000"))
        assert tracker.account.free_balance("USDT") == Decimal("155000")
        assert tracker.account.free_balance("BTC") == Decimal("0")

    def test_buy_then_sell_cycle(self, tracker) -> None:
        tracker.apply_trade(buy_trade("1.0", "50000"))
        # total_equity = 50000 (USDT) + 1.0 (BTC raw, no price conversion) = 50001.0
        assert tracker.account.free_balance("USDT") == Decimal("50000")
        assert tracker.account.free_balance("BTC") == Decimal("1.0")

        tracker.apply_trade(sell_trade("1.0", "55000"))
        assert tracker.account.free_balance("USDT") == Decimal("105000")
        assert tracker.account.free_balance("BTC") == Decimal("0")

    def test_commission_deducted(self, tracker) -> None:
        tracker.apply_trade(buy_trade("1.0", "50000", "50"))
        assert tracker.account.free_balance("USDT") == Decimal("49950")
        assert tracker.total_commission == Decimal("50")


class TestTradeHistory:
    def test_records_trades(self, tracker) -> None:
        t = buy_trade()
        tracker.apply_trade(t)
        assert len(tracker.trade_history) == 1
        assert tracker.trade_history[0] is t

    def test_multiple_trades(self, tracker) -> None:
        tracker.account.credit("BTC", Decimal("1.0"))
        tracker.apply_trade(buy_trade("0.5", "50000"))
        tracker.apply_trade(sell_trade("0.3", "55000"))
        assert len(tracker.trade_history) == 2


class TestPnLSnapshot:
    def test_defaults(self) -> None:
        snap = PnLSnapshot()
        assert snap.total_pnl == Decimal("0")

    def test_to_dict(self) -> None:
        snap = PnLSnapshot(total_pnl=Decimal("5000"))
        d = snap.to_dict()
        assert d["total_pnl"] == "5000"
