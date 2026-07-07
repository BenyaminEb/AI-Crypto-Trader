"""Tests for EquityCurve.

Records equity snapshots, computes max drawdown and max drawdown %.
Edge cases: all up, all down, zigzag.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.backtesting.equity_curve import EquityCurve


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def ts() -> datetime:
    return datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc)


def t(offset: int) -> datetime:
    """Helper: timestamp with minute offset."""
    return datetime(2025, 1, 1, 12, offset, tzinfo=timezone.utc)


# ── Tests ───────────────────────────────────────────────────────────


class TestEquityCurve:
    def test_initial_capital_record(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        assert curve.values == (Decimal("100000"),)
        assert curve.timestamps == ()

    def test_single_record(self, ts: datetime) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("101000"), ts)
        assert len(curve.values) == 2
        assert len(curve.timestamps) == 1
        assert curve.values[0] == Decimal("100000")
        assert curve.values[1] == Decimal("101000")
        assert curve.timestamps[0] == ts

    def test_multiple_records(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("101000"), t(1))
        curve.record(Decimal("102000"), t(2))
        curve.record(Decimal("103000"), t(3))
        assert len(curve.values) == 4
        assert curve.values == (
            Decimal("100000"),
            Decimal("101000"),
            Decimal("102000"),
            Decimal("103000"),
        )
        assert len(curve.timestamps) == 3

    def test_peak_tracking(self) -> None:
        """Peak should update when equity goes higher."""
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("110000"), t(1))  # new peak
        curve.record(Decimal("105000"), t(2))  # below peak
        curve.record(Decimal("120000"), t(3))  # new peak
        curve.record(Decimal("115000"), t(4))  # below peak
        assert curve.max_drawdown() == Decimal("5000")  # 120k - 115k

    # ── Max drawdown absolute ─────────────────────────────────

    def test_max_drawdown_no_drawdown(self) -> None:
        """All up — no drawdown."""
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("101000"), t(1))
        curve.record(Decimal("102000"), t(2))
        curve.record(Decimal("103000"), t(3))
        assert curve.max_drawdown() == Decimal("0")

    def test_max_drawdown_all_down(self) -> None:
        """All down — max drawdown is initial - final."""
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("90000"), t(1))
        curve.record(Decimal("80000"), t(2))
        curve.record(Decimal("70000"), t(3))
        assert curve.max_drawdown() == Decimal("30000")  # 100k - 70k

    def test_max_drawdown_zigzag(self) -> None:
        """Zigzag pattern — correct peak-to-trough."""
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("110000"), t(1))  # peak
        curve.record(Decimal("95000"), t(2))   # trough
        curve.record(Decimal("105000"), t(3))  # recovery
        curve.record(Decimal("90000"), t(4))   # new trough
        # Max DD = 110k - 90k = 20k
        assert curve.max_drawdown() == Decimal("20000")

    def test_max_drawdown_single_value(self) -> None:
        """Only initial value — no drawdown."""
        curve = EquityCurve(Decimal("100000"))
        assert curve.max_drawdown() == Decimal("0")

    def test_max_drawdown_two_values_down(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("80000"), t(1))
        assert curve.max_drawdown() == Decimal("20000")

    def test_max_drawdown_two_values_up(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("120000"), t(1))
        assert curve.max_drawdown() == Decimal("0")

    def test_max_drawdown_recovery_below_peak(self) -> None:
        """Recover but don't exceed peak — drawdown from original peak."""
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("120000"), t(1))  # peak
        curve.record(Decimal("110000"), t(2))  # drop
        curve.record(Decimal("115000"), t(3))  # partial recovery
        assert curve.max_drawdown() == Decimal("10000")  # 120k - 110k

    # ── Max drawdown percentage ───────────────────────────────

    def test_max_drawdown_pct_all_up(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("101000"), t(1))
        curve.record(Decimal("102000"), t(2))
        assert curve.max_drawdown_pct() == Decimal("0")

    def test_max_drawdown_pct_all_down(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("90000"), t(1))
        curve.record(Decimal("80000"), t(2))
        # Peak = 100k, trough = 80k, dd_pct = (100k-80k)/100k * 100 = 20
        assert curve.max_drawdown_pct() == Decimal("20")

    def test_max_drawdown_pct_zigzag(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("110000"), t(1))  # peak
        curve.record(Decimal("99000"), t(2))   # drop 10%
        curve.record(Decimal("105000"), t(3))
        curve.record(Decimal("88000"), t(4))   # drop 20%
        # Max DD pct = (110k - 88k) / 110k * 100 = 20%
        assert curve.max_drawdown_pct() == Decimal("20")

    def test_max_drawdown_pct_single_value(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        assert curve.max_drawdown_pct() == Decimal("0")

    def test_max_drawdown_pct_small_numbers(self) -> None:
        curve = EquityCurve(Decimal("100"))
        curve.record(Decimal("150"), t(1))
        curve.record(Decimal("75"), t(2))
        # Peak = 150, trough = 75, dd_pct = (150-75)/150 * 100 = 50
        assert curve.max_drawdown_pct() == Decimal("50")

    # ── Values and timestamps immutability ────────────────────

    def test_values_immutable(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("101000"), t(1))
        curve.record(Decimal("102000"), t(2))
        values = curve.values
        assert isinstance(values, tuple)
        # Verify tuple equality
        assert values == (Decimal("100000"), Decimal("101000"), Decimal("102000"))

    def test_timestamps_immutable(self) -> None:
        curve = EquityCurve(Decimal("100000"))
        curve.record(Decimal("101000"), t(1))
        curve.record(Decimal("102000"), t(2))
        timestamps = curve.timestamps
        assert isinstance(timestamps, tuple)
        assert len(timestamps) == 2

    # ── Integration: record then calculate ────────────────────

    def test_record_then_max_drawdown(self) -> None:
        curve = EquityCurve(Decimal("50000"))
        curve.record(Decimal("55000"), t(1))
        curve.record(Decimal("53000"), t(2))
        curve.record(Decimal("60000"), t(3))
        curve.record(Decimal("52000"), t(4))
        # Peak = 60000, trough after peak = 52000, DD = 8000
        assert curve.max_drawdown() == Decimal("8000")
        # DD pct = 8000/60000 * 100 = 13.333...
        expected_pct = (Decimal("60000") - Decimal("52000")) / Decimal("60000") * Decimal("100")
        assert curve.max_drawdown_pct() == expected_pct
