"""Volume Weighted Moving Average indicator."""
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
class VWMAIndicator(BaseIndicator):
    """Volume Weighted Moving Average."""

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="vwma",
            version="1.0.0",
            description="Volume Weighted Moving Average",
            category="trend",
            min_periods=self.period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        volumes = ctx.volumes
        if len(closes) < self.period or len(volumes) < self.period:
            return IndicatorResult(
                indicator="vwma",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )
        values: list[Decimal] = []
        for i in range(len(closes) - self.period + 1):
            price_window = closes[i : i + self.period]
            vol_window = volumes[i : i + self.period]
            pv_sum = sum((p * v for p, v in zip(price_window, vol_window)), DECIMAL_ZERO)
            v_sum = sum(vol_window, DECIMAL_ZERO)
            values.append(pv_sum / v_sum if v_sum > DECIMAL_ZERO else DECIMAL_ZERO)
        return IndicatorResult(
            indicator="vwma",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
            metadata={"period": self.period},
        )
