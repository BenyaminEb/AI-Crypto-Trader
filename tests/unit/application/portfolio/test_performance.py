"""Tests for PerformanceTracker and PnLCalculator."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.portfolio.performance import (
    PnLCalculator,
    PerformanceTracker,
)


class TestPnLCalculator:
    def test_total_pnl(self) -> None:
        assert PnLCalculator.total_pnl(Decimal("5000"), Decimal("1000")) == Decimal("6000")

    def test_total_pnl_negative(self) -> None:
        assert PnLCalculator.total_pnl(Decimal("-500"), Decimal("200")) == Decimal("-300")

    def test_total_pnl_zero(self) -> None:
        assert PnLCalculator.total_pnl(Decimal("0"), Decimal("0")) == Decimal("0")

    def test_return_percent_positive(self) -> None:
        ret = PnLCalculator.return_percent(Decimal("5000"), Decimal("100000"))
        assert ret == Decimal("5.00")

    def test_return_percent_zero_capital(self) -> None:
        ret = PnLCalculator.return_percent(Decimal("5000"), Decimal("0"))
        assert ret == Decimal("0")

    def test_return_percent_negative(self) -> None:
        ret = PnLCalculator.return_percent(Decimal("-2000"), Decimal("100000"))
        assert ret == Decimal("-2.00")

    def test_daily_return_normal(self) -> None:
        ret = PnLCalculator.daily_return(Decimal("11000"), Decimal("10000"))
        assert ret == Decimal("0.1000")  # 10%

    def test_daily_return_negative(self) -> None:
        ret = PnLCalculator.daily_return(Decimal("9000"), Decimal("10000"))
        assert ret == Decimal("-0.1000")

    def test_daily_return_zero_previous(self) -> None:
        ret = PnLCalculator.daily_return(Decimal("10000"), Decimal("0"))
        assert ret == Decimal("0")


class TestPerformanceTracker:
    def test_initial_state(self) -> None:
        pt = PerformanceTracker()
        assert pt.equity_curve == []
        assert pt.daily_returns == []

    def test_record_equity_first_value(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        assert pt.equity_curve == [Decimal("100000")]
        assert pt.daily_returns == []

    def test_record_equity_multiple(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("110000"))
        pt.record_equity(Decimal("105000"))
        assert pt.equity_curve == [Decimal("100000"), Decimal("110000"), Decimal("105000")]
        assert len(pt.daily_returns) == 2

    def test_equity_curve_returns_copy(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100"))
        curve = pt.equity_curve
        curve.append(Decimal("999"))
        assert pt.equity_curve == [Decimal("100")]

    def test_sharpe_ratio_insufficient_data(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))  # Only 1 point, no returns
        assert pt.sharpe_ratio() == Decimal("0")

    def test_sharpe_ratio_no_variance(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("100000"))
        # All returns = 0, no variance
        assert pt.sharpe_ratio() == Decimal("0")

    def test_sharpe_ratio_normal(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("101000"))  # +1%
        pt.record_equity(Decimal("102000"))  # +0.99%
        pt.record_equity(Decimal("103000"))  # +0.98%
        ratio = pt.sharpe_ratio()
        # Should produce some positive value
        assert ratio > Decimal("0")

    def test_sortino_ratio_insufficient_data(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        assert pt.sortino_ratio() == Decimal("0")

    def test_sortino_ratio_no_negative(self) -> None:
        """No negative returns → 999 (perfect)."""
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("101000"))
        pt.record_equity(Decimal("102000"))
        assert pt.sortino_ratio() == Decimal("999")

    def test_sortino_ratio_with_negatives(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("105000"))  # +5%
        pt.record_equity(Decimal("95000"))   # -9.52%
        pt.record_equity(Decimal("100000"))  # +5.26%
        ratio = pt.sortino_ratio()
        assert ratio is not None

    def test_max_drawdown_empty(self) -> None:
        pt = PerformanceTracker()
        assert pt.max_drawdown() == Decimal("0")

    def test_max_drawdown_single_value(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        assert pt.max_drawdown() == Decimal("0")

    def test_max_drawdown_no_drawdown(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("110000"))
        pt.record_equity(Decimal("120000"))
        assert pt.max_drawdown() == Decimal("0.00")

    def test_max_drawdown_with_drawdown(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("80000"))
        pt.record_equity(Decimal("90000"))
        assert pt.max_drawdown() == Decimal("20.00")

    def test_max_drawdown_multiple_peaks(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("120000"))  # Peak
        pt.record_equity(Decimal("90000"))   # 25% DD from 120k
        pt.record_equity(Decimal("80000"))   # 33.33% DD
        assert pt.max_drawdown() == Decimal("33.33")

    def test_reset(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("90000"))
        pt.reset()
        assert pt.equity_curve == []
        assert pt.daily_returns == []

    def test_daily_returns_tracking(self) -> None:
        pt = PerformanceTracker()
        pt.record_equity(Decimal("100000"))
        pt.record_equity(Decimal("110000"))  # +10%
        pt.record_equity(Decimal("99000"))   # -10% (from 110k)
        returns = pt.daily_returns
        assert len(returns) == 2
        assert returns[0] == Decimal("0.1000")
        assert returns[1] == Decimal("-0.1000")
