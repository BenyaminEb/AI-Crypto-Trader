"""Volume Weighted Average Price indicator."""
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
class VWAPIndicator(BaseIndicator):
    """Volume Weighted Average Price — intraday benchmark.

    Single value per session (cumulative). Period ignored — uses all data.
    """

    period: int = 0  # Unused — VWAP is cumulative

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="vwap",
            version="1.0.0",
            description="Volume Weighted Average Price",
            category="volatility",
            min_periods=1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        volumes = ctx.volumes
        if not closes or not volumes:
            return IndicatorResult(
                indicator="vwap",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        n = min(len(closes), len(highs), len(lows), len(volumes))
        cum_pv = DECIMAL_ZERO
        cum_vol = DECIMAL_ZERO
        values: list[Decimal] = []

        for i in range(n):
            typical = (highs[i] + lows[i] + closes[i]) / Decimal("3")
            cum_pv += typical * volumes[i]
            cum_vol += volumes[i]
            if cum_vol > DECIMAL_ZERO:
                values.append(cum_pv / cum_vol)
            else:
                values.append(DECIMAL_ZERO)

        return IndicatorResult(
            indicator="vwap",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
        )
