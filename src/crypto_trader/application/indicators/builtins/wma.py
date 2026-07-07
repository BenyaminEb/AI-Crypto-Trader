"""Weighted Moving Average indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)

DECIMAL_ZERO = Decimal("0")


@dataclass
class WMAIndicator(BaseIndicator):
    """Weighted Moving Average — linear weighting."""

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="wma",
            version="1.0.0",
            description="Weighted Moving Average",
            category="trend",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        if len(closes) < self.period:
            return IndicatorResult(
                indicator="wma",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )
        # WMA: weight = position in window (most recent gets highest weight)
        values: list[Decimal] = []
        for i in range(len(closes) - self.period + 1):
            window = closes[i : i + self.period]
            weighted_sum = DECIMAL_ZERO
            weight_sum = DECIMAL_ZERO
            for j, v in enumerate(window, 1):
                weighted_sum += v * Decimal(str(j))
                weight_sum += Decimal(str(j))
            values.append(weighted_sum / weight_sum)
        return IndicatorResult(
            indicator="wma",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
            metadata={"period": self.period},
        )
