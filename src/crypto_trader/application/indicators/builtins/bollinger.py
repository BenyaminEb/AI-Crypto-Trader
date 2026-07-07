"""Bollinger Bands indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import mean, sma, stddev

DECIMAL_ZERO = Decimal("0")


@dataclass
class BollingerBandsIndicator(BaseIndicator):
    """Bollinger Bands — volatility bands around SMA."""

    period: int = 20
    std_dev: Decimal = Decimal("2")

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="bollinger_bands",
            version="1.0.0",
            description="Bollinger Bands",
            category="volatility",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        if len(closes) < self.period:
            return IndicatorResult(
                indicator="bollinger_bands",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        middle_band = sma(closes, self.period)
        upper_band: list[Decimal] = []
        lower_band: list[Decimal] = []

        for i in range(len(middle_band)):
            window = closes[i : i + self.period]
            sd = stddev(window, ddof=0)
            upper_band.append(middle_band[i] + self.std_dev * sd)
            lower_band.append(middle_band[i] - self.std_dev * sd)

        return IndicatorResult(
            indicator="bollinger_bands",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(middle_band),
            extra={
                "upper": tuple(upper_band),
                "lower": tuple(lower_band),
            },
            metadata={
                "period": self.period,
                "std_dev": str(self.std_dev),
            },
        )
