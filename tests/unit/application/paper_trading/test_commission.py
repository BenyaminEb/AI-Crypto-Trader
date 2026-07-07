"""Tests for commission models."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.paper_trading.commission import (
    FixedRateFeeModel,
    ZeroFeeModel,
    default_fee_model,
)


class TestFixedRateFeeModel:
    def test_default_taker(self) -> None:
        model = FixedRateFeeModel()
        comm = model.calculate_commission(Decimal("10000"), is_maker=False)
        assert comm == Decimal("10.0")  # 0.1%

    def test_default_maker(self) -> None:
        model = FixedRateFeeModel()
        comm = model.calculate_commission(Decimal("10000"), is_maker=True)
        assert comm == Decimal("8.0")  # 0.08%

    def test_custom_rate(self) -> None:
        model = FixedRateFeeModel(taker_rate="0.0005")
        comm = model.calculate_commission(Decimal("1000"))
        assert comm == Decimal("0.5")

    def test_zero_notional(self) -> None:
        model = FixedRateFeeModel()
        comm = model.calculate_commission(Decimal("0"))
        assert comm == Decimal("0")


class TestZeroFeeModel:
    def test_zero(self) -> None:
        model = ZeroFeeModel()
        assert model.calculate_commission(Decimal("10000")) == Decimal("0")


class TestDefaultFeeModel:
    def test_returns_fixed_rate(self) -> None:
        model = default_fee_model()
        assert isinstance(model, FixedRateFeeModel)
