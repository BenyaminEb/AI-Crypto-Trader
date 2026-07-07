"""Average True Range indicator."""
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
class ATRIndicator(BaseIndicator):
    """Average True Range — volatility measurement."""

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="atr",
            version="1.0.0",
            description="Average True Range",
            category="volatility",
            min_periods=self.period + 1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        if len(closes) < self.period + 1:
            return IndicatorResult(
                indicator="atr",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # True Range = max(high - low, |high - prev_close|, |low - prev_close|)
        tr_values: list[Decimal] = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
            tr_values.append(tr)

        # Wilder's smoothed ATR
        atr_values: list[Decimal] = []
        initial_atr = sum(tr_values[:self.period]) / Decimal(str(self.period))
        atr_values.append(initial_atr)

        for tr in tr_values[self.period:]:
            atr = (atr_values[-1] * (Decimal(str(self.period)) - Decimal("1")) + tr) / Decimal(str(self.period))
            atr_values.append(atr)

        return IndicatorResult(
            indicator="atr",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(atr_values),
            metadata={"period": self.period},
        )
