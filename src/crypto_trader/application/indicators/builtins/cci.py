"""Commodity Channel Index indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import mean, stddev

DECIMAL_ZERO = Decimal("0")
DECIMAL_0015 = Decimal("0.015")


@dataclass
class CCIIndicator(BaseIndicator):
    """Commodity Channel Index — momentum oscillator."""

    period: int = 20

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="cci",
            version="1.0.0",
            description="Commodity Channel Index",
            category="momentum",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        if len(closes) < self.period:
            return IndicatorResult(
                indicator="cci",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # Typical price = (high + low + close) / 3
        typical = [(h + l + c) / Decimal("3") for h, l, c in zip(highs, lows, closes)]

        values: list[Decimal] = []
        for i in range(len(typical) - self.period + 1):
            window = typical[i : i + self.period]
            tp = typical[i + self.period - 1]
            sma_val = mean(window)
            md = stddev(window, ddof=0)
            if md == DECIMAL_ZERO:
                values.append(DECIMAL_ZERO)
            else:
                cci = (tp - sma_val) / (DECIMAL_0015 * md)
                values.append(cci)

        return IndicatorResult(
            indicator="cci",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
            metadata={"period": self.period},
        )
