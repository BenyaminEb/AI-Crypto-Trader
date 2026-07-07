"""Tests for RiskCalculator — all static methods."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.risk.calculator import RiskCalculator


class TestRiskCalculator:
    def test_position_size_atr_normal(self) -> None:
        size = RiskCalculator.position_size_atr(
            account_equity=Decimal("100000"),
            atr_value=Decimal("1000"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
        )
        # risk_amount = 100000 * 0.02 = 2000
        # size = 2000 / 1000 = 2.0
        assert size == Decimal("2.00000")

    def test_position_size_atr_zero_atr(self) -> None:
        size = RiskCalculator.position_size_atr(
            account_equity=Decimal("100000"),
            atr_value=Decimal("0"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
        )
        assert size == Decimal("0")

    def test_position_size_atr_negative_atr(self) -> None:
        size = RiskCalculator.position_size_atr(
            account_equity=Decimal("100000"),
            atr_value=Decimal("-100"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
        )
        assert size == Decimal("0")

    def test_position_size_atr_zero_equity(self) -> None:
        size = RiskCalculator.position_size_atr(
            account_equity=Decimal("0"),
            atr_value=Decimal("1000"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
        )
        assert size == Decimal("0.00000")

    def test_position_size_atr_small_values(self) -> None:
        size = RiskCalculator.position_size_atr(
            account_equity=Decimal("1000"),
            atr_value=Decimal("0.5"),
            risk_percent=Decimal("1"),
            entry_price=Decimal("10"),
        )
        # risk_amount = 1000 * 0.01 = 10
        # size = 10 / 0.5 = 20.0
        assert size == Decimal("20.00000")

    # ── Kelly ──

    def test_position_size_kelly_normal(self) -> None:
        size = RiskCalculator.position_size_kelly(
            win_rate=Decimal("0.6"),
            avg_win=Decimal("200"),
            avg_loss=Decimal("100"),
            account_equity=Decimal("100000"),
            fraction=Decimal("0.25"),
        )
        # kelly = 0.6 - (0.4 / (200/100)) = 0.6 - 0.2 = 0.4
        # size = 100000 * 0.4 * 0.25 = 10000
        assert size == Decimal("10000.00000")

    def test_position_size_kelly_negative_kelly(self) -> None:
        """When Kelly % is negative/zero, return 0."""
        size = RiskCalculator.position_size_kelly(
            win_rate=Decimal("0.3"),
            avg_win=Decimal("100"),
            avg_loss=Decimal("200"),
            account_equity=Decimal("100000"),
        )
        # kelly = 0.3 - (0.7 / (100/200)) = 0.3 - 1.4 = -1.1
        assert size == Decimal("0")

    def test_position_size_kelly_zero_loss(self) -> None:
        size = RiskCalculator.position_size_kelly(
            win_rate=Decimal("0.6"),
            avg_win=Decimal("200"),
            avg_loss=Decimal("0"),
            account_equity=Decimal("100000"),
        )
        assert size == Decimal("0")

    def test_position_size_kelly_default_fraction(self) -> None:
        size = RiskCalculator.position_size_kelly(
            win_rate=Decimal("0.5"),
            avg_win=Decimal("100"),
            avg_loss=Decimal("100"),
            account_equity=Decimal("100000"),
        )
        # kelly = 0.5 - (0.5 / 1) = 0
        assert size == Decimal("0")

    # ── Fixed Fractional ──

    def test_position_size_fixed_fractional_normal(self) -> None:
        size = RiskCalculator.position_size_fixed_fractional(
            account_equity=Decimal("100000"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
            stop_loss_price=Decimal("49000"),
        )
        # risk_per_unit = 1000
        # risk_amount = 2000
        # size = 2000 / 1000 = 2.0
        assert size == Decimal("2.00000")

    def test_position_size_fixed_fractional_zero_risk(self) -> None:
        size = RiskCalculator.position_size_fixed_fractional(
            account_equity=Decimal("100000"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
            stop_loss_price=Decimal("50000"),  # No risk per unit
        )
        assert size == Decimal("0")

    def test_position_size_fixed_fractional_stop_above_entry(self) -> None:
        """Stop above entry for short positions."""
        size = RiskCalculator.position_size_fixed_fractional(
            account_equity=Decimal("100000"),
            risk_percent=Decimal("2"),
            entry_price=Decimal("50000"),
            stop_loss_price=Decimal("51000"),
        )
        # risk_per_unit = 1000
        # size = 2000 / 1000 = 2.0
        assert size == Decimal("2.00000")

    # ── Drawdown ──

    def test_drawdown_percent_normal(self) -> None:
        dd = RiskCalculator.drawdown_percent(
            current_equity=Decimal("80000"),
            peak_equity=Decimal("100000"),
        )
        assert dd == Decimal("20.00")

    def test_drawdown_percent_no_drawdown(self) -> None:
        dd = RiskCalculator.drawdown_percent(
            current_equity=Decimal("100000"),
            peak_equity=Decimal("100000"),
        )
        assert dd == Decimal("0.00")

    def test_drawdown_percent_above_peak(self) -> None:
        dd = RiskCalculator.drawdown_percent(
            current_equity=Decimal("110000"),
            peak_equity=Decimal("100000"),
        )
        assert dd == Decimal("-10.00")

    def test_drawdown_percent_zero_peak(self) -> None:
        dd = RiskCalculator.drawdown_percent(
            current_equity=Decimal("100"),
            peak_equity=Decimal("0"),
        )
        assert dd == Decimal("0")

    # ── Exposure ──

    def test_exposure_percent_normal(self) -> None:
        ep = RiskCalculator.exposure_percent(
            current_exposure=Decimal("50000"),
            total_equity=Decimal("100000"),
        )
        assert ep == Decimal("50.00")

    def test_exposure_percent_zero_equity(self) -> None:
        ep = RiskCalculator.exposure_percent(
            current_exposure=Decimal("50000"),
            total_equity=Decimal("0"),
        )
        assert ep == Decimal("0")

    def test_exposure_percent_zero_exposure(self) -> None:
        ep = RiskCalculator.exposure_percent(
            current_exposure=Decimal("0"),
            total_equity=Decimal("100000"),
        )
        assert ep == Decimal("0.00")

    # ── Daily Loss ──

    def test_daily_loss_percent_normal(self) -> None:
        dl = RiskCalculator.daily_loss_percent(
            daily_loss=Decimal("500"),
            total_equity=Decimal("100000"),
        )
        assert dl == Decimal("0.50")

    def test_daily_loss_percent_zero_equity(self) -> None:
        dl = RiskCalculator.daily_loss_percent(
            daily_loss=Decimal("500"),
            total_equity=Decimal("0"),
        )
        assert dl == Decimal("0")

    def test_daily_loss_percent_no_loss(self) -> None:
        dl = RiskCalculator.daily_loss_percent(
            daily_loss=Decimal("0"),
            total_equity=Decimal("100000"),
        )
        assert dl == Decimal("0.00")

    # ── Risk/Reward ──

    def test_risk_reward_ratio_normal(self) -> None:
        rr = RiskCalculator.risk_reward_ratio(
            entry_price=Decimal("100"),
            stop_loss=Decimal("90"),
            take_profit=Decimal("130"),
        )
        # risk=10, reward=30, rr=3.0
        assert rr == Decimal("3.00")

    def test_risk_reward_ratio_zero_risk(self) -> None:
        rr = RiskCalculator.risk_reward_ratio(
            entry_price=Decimal("100"),
            stop_loss=Decimal("100"),
            take_profit=Decimal("130"),
        )
        assert rr == Decimal("999")

    def test_risk_reward_ratio_short(self) -> None:
        """Short: entry below stop, above take_profit."""
        rr = RiskCalculator.risk_reward_ratio(
            entry_price=Decimal("100"),
            stop_loss=Decimal("110"),
            take_profit=Decimal("80"),
        )
        # risk=10, reward=20, rr=2.0
        assert rr == Decimal("2.00")

    def test_risk_reward_ratio_one_to_one(self) -> None:
        rr = RiskCalculator.risk_reward_ratio(
            entry_price=Decimal("100"),
            stop_loss=Decimal("95"),
            take_profit=Decimal("105"),
        )
        # risk=5, reward=5, rr=1.0
        assert rr == Decimal("1.00")
