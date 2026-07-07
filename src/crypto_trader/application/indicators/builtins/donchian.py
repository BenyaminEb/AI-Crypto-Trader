"""Donchian Channel indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import highest, lowest


@dataclass
class DonchianChannelIndicator(BaseIndicator):
    """Donchian Channel — highest high / lowest low channel."""

    period: int = 20

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="donchian",
            version="1.0.0",
            description="Donchian Channel",
            category="trend",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        if len(highs) < self.period or len(lows) < self.period:
            return IndicatorResult(
                indicator="donchian",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        upper = highest(highs, self.period)
        lower = lowest(lows, self.period)
        middle = [(u + l) / Decimal("2") for u, l in zip(upper, lower)]

        return IndicatorResult(
            indicator="donchian",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(middle),
            extra={
                "upper": tuple(upper),
                "lower": tuple(lower),
            },
            metadata={"period": self.period},
        )
