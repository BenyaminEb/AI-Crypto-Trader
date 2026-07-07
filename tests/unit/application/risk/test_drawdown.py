"""Tests for DrawdownMonitor."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.risk.drawdown import DrawdownMonitor


@pytest.fixture
def monitor() -> DrawdownMonitor:
    return DrawdownMonitor()


class TestDrawdownMonitor:
    def test_initial_state(self, monitor: DrawdownMonitor) -> None:
        assert monitor.peak_equity == Decimal("0")
        assert monitor.current_drawdown_percent == Decimal("0")
        assert monitor.max_drawdown_percent == Decimal("0")

    def test_update_equity_new_high(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        assert monitor.peak_equity == Decimal("100000")
        assert monitor.current_drawdown_percent == Decimal("0")

    def test_update_equity_drawdown(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("80000"))
        assert monitor.peak_equity == Decimal("100000")
        assert monitor.current_drawdown_percent == Decimal("20.00")
        assert monitor.max_drawdown_percent == Decimal("20.00")

    def test_update_equity_recovery(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("80000"))
        monitor.update_equity(Decimal("90000"))
        assert monitor.peak_equity == Decimal("100000")
        assert monitor.current_drawdown_percent == Decimal("10.00")
        assert monitor.max_drawdown_percent == Decimal("20.00")

    def test_update_equity_new_high_after_drawdown(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("80000"))
        monitor.update_equity(Decimal("120000"))
        assert monitor.peak_equity == Decimal("120000")
        assert monitor.current_drawdown_percent == Decimal("0")

    def test_max_drawdown_persists(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("70000"))  # 30% drawdown
        monitor.update_equity(Decimal("95000"))
        assert monitor.max_drawdown_percent == Decimal("30.00")

    def test_multiple_drawdowns_max_tracked(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("85000"))  # 15%
        assert monitor.max_drawdown_percent == Decimal("15.00")
        monitor.update_equity(Decimal("105000"))  # New peak
        assert monitor.max_drawdown_percent == Decimal("15.00")
        monitor.update_equity(Decimal("80000"))  # ~23.8%
        assert monitor.max_drawdown_percent > Decimal("15.00")

    def test_sequential_highs(self, monitor: DrawdownMonitor) -> None:
        """Each new high resets current drawdown and updates peak."""
        monitor.update_equity(Decimal("50000"))
        monitor.update_equity(Decimal("60000"))
        assert monitor.peak_equity == Decimal("60000")
        assert monitor.current_drawdown_percent == Decimal("0")

    def test_reset(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("80000"))
        monitor.reset()
        assert monitor.peak_equity == Decimal("0")
        assert monitor.current_drawdown_percent == Decimal("0")
        assert monitor.max_drawdown_percent == Decimal("0")

    def test_small_drawdown(self, monitor: DrawdownMonitor) -> None:
        monitor.update_equity(Decimal("100000"))
        monitor.update_equity(Decimal("99000"))
        assert monitor.current_drawdown_percent == Decimal("1.00")

    def test_zero_initial_peak_edge(self, monitor: DrawdownMonitor) -> None:
        """Updating equity starts with zero peak."""
        monitor.update_equity(Decimal("0"))
        assert monitor.peak_equity == Decimal("0")
        assert monitor.current_drawdown_percent == Decimal("0")
