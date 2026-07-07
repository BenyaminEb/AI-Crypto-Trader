"""Tests for slippage models."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.paper_trading.slippage import (
    FixedSlippageModel,
    OrderBookSlippageModel,
    ZeroSlippageModel,
    default_slippage_model,
)


class TestFixedSlippageModel:
    def test_default_rate(self) -> None:
        model = FixedSlippageModel()
        offset = model.calculate_slippage(Decimal("50000"), Decimal("1.0"))
        assert offset == Decimal("25.0")  # 0.05%

    def test_custom_rate(self) -> None:
        model = FixedSlippageModel(slippage_rate="0.001")
        offset = model.calculate_slippage(Decimal("1000"), Decimal("10"))
        assert offset == Decimal("1.0")  # 0.1%

    def test_zero_quantity(self) -> None:
        model = FixedSlippageModel()
        offset = model.calculate_slippage(Decimal("50000"), Decimal("0"))
        assert offset == Decimal("0")


class TestOrderBookSlippageModel:
    def test_returns_zero_by_default(self) -> None:
        model = OrderBookSlippageModel()
        offset = model.calculate_slippage(Decimal("50000"), Decimal("1.0"))
        assert offset == Decimal("0")


class TestZeroSlippageModel:
    def test_zero(self) -> None:
        model = ZeroSlippageModel()
        offset = model.calculate_slippage(Decimal("50000"), Decimal("1.0"))
        assert offset == Decimal("0")


class TestDefaultSlippageModel:
    def test_returns_fixed(self) -> None:
        model = default_slippage_model()
        assert isinstance(model, FixedSlippageModel)
