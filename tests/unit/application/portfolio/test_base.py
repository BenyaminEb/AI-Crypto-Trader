"""Tests for portfolio base: PortfolioSnapshot, PortfolioMetrics."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.portfolio.base import (
    PortfolioMetrics,
    PortfolioSnapshot,
)


class TestPortfolioSnapshot:
    def test_default_values(self) -> None:
        snap = PortfolioSnapshot()
        assert snap.total_equity == Decimal("0")
        assert snap.cash_balance == Decimal("0")
        assert snap.open_position_count == 0
        assert snap.open_positions == ()
        assert snap.closed_positions == ()
        assert snap.realized_pnl == Decimal("0")
        assert snap.unrealized_pnl == Decimal("0")
        assert snap.total_pnl == Decimal("0")
        assert isinstance(snap.timestamp, datetime)

    def test_custom_values(self) -> None:
        ts = datetime(2025, 1, 1, tzinfo=timezone.utc)
        snap = PortfolioSnapshot(
            total_equity=Decimal("100000"),
            cash_balance=Decimal("50000"),
            open_position_count=2,
            open_positions=({"symbol": "BTC/USDT"}, {"symbol": "ETH/USDT"}),
            realized_pnl=Decimal("5000"),
            unrealized_pnl=Decimal("1000"),
            total_pnl=Decimal("6000"),
            timestamp=ts,
        )
        assert snap.total_equity == Decimal("100000")
        assert snap.open_position_count == 2
        assert len(snap.open_positions) == 2

    def test_to_dict(self) -> None:
        snap = PortfolioSnapshot(
            total_equity=Decimal("100000"),
            cash_balance=Decimal("50000"),
            open_position_count=3,
            realized_pnl=Decimal("2000"),
            unrealized_pnl=Decimal("500"),
            total_pnl=Decimal("2500"),
        )
        d = snap.to_dict()
        assert d["total_equity"] == "100000"
        assert d["cash_balance"] == "50000"
        assert d["open_position_count"] == 3
        assert d["total_pnl"] == "2500"

    def test_frozen(self) -> None:
        snap = PortfolioSnapshot()
        with pytest.raises(Exception):
            snap.total_equity = Decimal("1")  # type: ignore[misc]


class TestPortfolioMetrics:
    def test_default_values(self) -> None:
        pm = PortfolioMetrics()
        assert pm.total_equity == Decimal("0")
        assert pm.cash_balance == Decimal("0")
        assert pm.realized_pnl == Decimal("0")
        assert pm.unrealized_pnl == Decimal("0")
        assert pm.total_pnl == Decimal("0")
        assert pm.total_commission == Decimal("0")
        assert pm.open_position_count == 0
        assert pm.win_rate == Decimal("0")
        assert pm.profit_factor == Decimal("0")
        assert pm.sharpe_ratio == Decimal("0")
        assert pm.sortino_ratio == Decimal("0")
        assert pm.max_drawdown == Decimal("0")
        assert pm.avg_win == Decimal("0")
        assert pm.avg_loss == Decimal("0")
        assert pm.exposure == Decimal("0")
        assert pm.portfolio_value == Decimal("0")
        assert isinstance(pm.timestamp, datetime)

    def test_custom_values(self) -> None:
        pm = PortfolioMetrics(
            total_equity=Decimal("100000"),
            cash_balance=Decimal("40000"),
            realized_pnl=Decimal("10000"),
            unrealized_pnl=Decimal("2000"),
            total_pnl=Decimal("12000"),
            total_commission=Decimal("50"),
            open_position_count=3,
            win_rate=Decimal("0.6"),
            profit_factor=Decimal("1.5"),
            sharpe_ratio=Decimal("1.2"),
            sortino_ratio=Decimal("1.8"),
            max_drawdown=Decimal("15"),
            avg_win=Decimal("500"),
            avg_loss=Decimal("300"),
            exposure=Decimal("60000"),
            portfolio_value=Decimal("100000"),
        )
        assert pm.win_rate == Decimal("0.6")
        assert pm.sharpe_ratio == Decimal("1.2")

    def test_to_dict(self) -> None:
        pm = PortfolioMetrics(
            total_equity=Decimal("100000"),
            cash_balance=Decimal("40000"),
            realized_pnl=Decimal("5000"),
            unrealized_pnl=Decimal("500"),
            total_pnl=Decimal("5500"),
            total_commission=Decimal("25"),
        )
        d = pm.to_dict()
        assert d["total_equity"] == "100000"
        assert d["total_pnl"] == "5500"
        assert d["total_commission"] == "25"

    def test_frozen(self) -> None:
        pm = PortfolioMetrics()
        with pytest.raises(Exception):
            pm.total_equity = Decimal("1")  # type: ignore[misc]
