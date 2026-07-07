"""Simple Moving Average indicator."""
from __future__ import annotations

from dataclasses import dataclass, field

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import emma, mean, sma

DECIMAL_ZERO = __import__("decimal").Decimal("0")


@dataclass
class SMAIndicator(BaseIndicator):
    """Simple Moving Average.

    Period defaults to 14. Returns price values.
    """

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="sma",
            version="1.0.0",
            description="Simple Moving Average",
            category="trend",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        if len(closes) < self.period:
            return IndicatorResult(
                indicator="sma",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )
        values = sma(closes, self.period)
        return IndicatorResult(
            indicator="sma",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
            metadata={"period": self.period},
        )
