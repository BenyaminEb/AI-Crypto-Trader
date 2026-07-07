"""SuperTrend indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import mean

DECIMAL_ZERO = Decimal("0")


@dataclass
class SuperTrendIndicator(BaseIndicator):
    """SuperTrend — trend following with ATR-based bands.

    Standard: period=10, multiplier=3.
    """

    period: int = 10
    multiplier: Decimal = Decimal("3")

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="supertrend",
            version="1.0.0",
            description="SuperTrend",
            category="trend",
            min_periods=self.period + 1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        if len(closes) < self.period + 1:
            return IndicatorResult(
                indicator="supertrend",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # ATR calculation
        tr_values: list[Decimal] = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
            tr_values.append(tr)

        # SMA of TR as initial ATR
        atr_values: list[Decimal] = []
        initial_atr = sum(tr_values[:self.period]) / Decimal(str(self.period))
        atr_values.append(initial_atr)
        for tr in tr_values[self.period:]:
            atr = (atr_values[-1] * (Decimal(str(self.period)) - Decimal("1")) + tr) / Decimal(str(self.period))
            atr_values.append(atr)

        # SuperTrend calculation
        supertrend_values: list[Decimal] = []
        direction_values: list[int] = []  # 1 = up, -1 = down
        prev_upper = DECIMAL_ZERO
        prev_lower = DECIMAL_ZERO
        prev_direction = 1

        # ATR values start at index `period` in tr_values, corresponding close index = period
        for i in range(len(atr_values)):
            idx = i + self.period  # corresponding close index
            hl2 = (highs[idx] + lows[idx]) / Decimal("2")
            atr_val = atr_values[i]

            basic_upper = hl2 + self.multiplier * atr_val
            basic_lower = hl2 - self.multiplier * atr_val

            # Final upper/lower bands
            if i == 0:
                final_upper = basic_upper
                final_lower = basic_lower
            else:
                final_upper = basic_upper if basic_upper < prev_upper or closes[idx] > prev_upper else prev_upper
                final_lower = basic_lower if basic_lower > prev_lower or closes[idx] < prev_lower else prev_lower

            prev_upper = final_upper
            prev_lower = final_lower

            # Direction
            if closes[idx] <= final_upper:
                direction = -1 if i == 0 else -1 if prev_direction == 1 and closes[idx] > final_upper else prev_direction
            else:
                direction = 1

            # Determine actual value
            if direction == 1:
                supertrend_values.append(final_lower)
            else:
                supertrend_values.append(final_upper)

            direction_values.append(direction)
            prev_direction = direction

        return IndicatorResult(
            indicator="supertrend",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(supertrend_values),
            extra={
                "direction": tuple(Decimal(str(d)) for d in direction_values),
            },
            metadata={
                "period": self.period,
                "multiplier": str(self.multiplier),
            },
        )
