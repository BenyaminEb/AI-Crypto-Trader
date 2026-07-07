"""Tests for PositionSizer."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.risk.calculator import RiskCalculator
from crypto_trader.application.risk.position_sizer import PositionSizer


@pytest.fixture
def sizer() -> PositionSizer:
    return PositionSizer()


class TestPositionSizer:
    def test_atr_sized(self, sizer: PositionSizer) -> None:
        size = sizer.atr_sized(
            equity=Decimal("100000"),
            atr=Decimal("1000"),
            risk_percent=Decimal("2"),
            price=Decimal("50000"),
        )
        assert size == Decimal("2.00000")

    def test_atr_sized_zero_atr(self, sizer: PositionSizer) -> None:
        size = sizer.atr_sized(
            equity=Decimal("100000"),
            atr=Decimal("0"),
            risk_percent=Decimal("2"),
            price=Decimal("50000"),
        )
        assert size == Decimal("0")

    def test_kelly_sized(self, sizer: PositionSizer) -> None:
        size = sizer.kelly_sized(
            equity=Decimal("100000"),
            win_rate=Decimal("0.6"),
            avg_win=Decimal("200"),
            avg_loss=Decimal("100"),
        )
        assert size == Decimal("10000.00000")

    def test_kelly_sized_custom_fraction(self, sizer: PositionSizer) -> None:
        size = sizer.kelly_sized(
            equity=Decimal("100000"),
            win_rate=Decimal("0.6"),
            avg_win=Decimal("200"),
            avg_loss=Decimal("100"),
            fraction=Decimal("0.5"),
        )
        assert size == Decimal("20000.00000")

    def test_kelly_sized_negative(self, sizer: PositionSizer) -> None:
        size = sizer.kelly_sized(
            equity=Decimal("100000"),
            win_rate=Decimal("0.3"),
            avg_win=Decimal("100"),
            avg_loss=Decimal("200"),
        )
        assert size == Decimal("0")

    def test_fixed_fractional(self, sizer: PositionSizer) -> None:
        size = sizer.fixed_fractional(
            equity=Decimal("100000"),
            risk_percent=Decimal("2"),
            entry=Decimal("50000"),
            stop=Decimal("49000"),
        )
        assert size == Decimal("2.00000")

    def test_fixed_fractional_no_risk(self, sizer: PositionSizer) -> None:
        size = sizer.fixed_fractional(
            equity=Decimal("100000"),
            risk_percent=Decimal("2"),
            entry=Decimal("50000"),
            stop=Decimal("50000"),
        )
        assert size == Decimal("0")

    def test_default_calculator(self) -> None:
        sizer = PositionSizer()
        assert isinstance(sizer._calculator, RiskCalculator)

    def test_custom_calculator(self) -> None:
        calc = RiskCalculator()
        sizer = PositionSizer(calculator=calc)
        assert sizer._calculator is calc

    def test_atr_sized_zero_equity(self, sizer: PositionSizer) -> None:
        size = sizer.atr_sized(
            equity=Decimal("0"),
            atr=Decimal("1000"),
            risk_percent=Decimal("2"),
            price=Decimal("50000"),
        )
        assert size == Decimal("0.00000")
