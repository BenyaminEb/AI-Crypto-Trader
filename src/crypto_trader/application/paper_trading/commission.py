"""Commission and fee simulation.

Configurable fee models: fixed-rate, tiered, exchange-specific.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Protocol


class FeeModel(Protocol):
    """Protocol for commission calculation strategies."""

    def calculate_commission(
        self,
        notional: Decimal,
        is_maker: bool = False,
    ) -> Decimal:
        """Return commission in quote currency for a trade notional."""
        ...


class FixedRateFeeModel:
    """Simple flat-rate commission model.

    Default: 0.1% taker, 0.08% maker (Binance spot-like).
    """

    def __init__(
        self,
        taker_rate: str = "0.001",
        maker_rate: str = "0.0008",
    ) -> None:
        self.taker_rate = Decimal(taker_rate)
        self.maker_rate = Decimal(maker_rate)

    def calculate_commission(
        self,
        notional: Decimal,
        is_maker: bool = False,
    ) -> Decimal:
        rate = self.maker_rate if is_maker else self.taker_rate
        return (notional * rate).quantize(Decimal("0.00000001"))


class ZeroFeeModel:
    """No commission. Useful for simplified tests."""

    def calculate_commission(
        self,
        notional: Decimal,
        is_maker: bool = False,
    ) -> Decimal:
        return Decimal("0")


def default_fee_model() -> FixedRateFeeModel:
    """Return the default commission model."""
    return FixedRateFeeModel()
