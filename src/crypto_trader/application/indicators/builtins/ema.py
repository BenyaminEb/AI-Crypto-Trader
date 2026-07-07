"""Exponential Moving Average indicator."""
from __future__ import annotations

from dataclasses import dataclass

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import emma


@dataclass
class EMAIndicator(BaseIndicator):
    """Exponential Moving Average."""

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="ema",
            version="1.0.0",
            description="Exponential Moving Average",
            category="trend",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        if len(closes) < self.period:
            return IndicatorResult(
                indicator="ema",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )
        values = emma(closes, self.period)
        return IndicatorResult(
            indicator="ema",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
            metadata={"period": self.period},
        )
