"""Money Flow Index indicator."""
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
DECIMAL_100 = Decimal("100")


@dataclass
class MFIIndicator(BaseIndicator):
    """Money Flow Index — volume-weighted RSI."""

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="mfi",
            version="1.0.0",
            description="Money Flow Index",
            category="volume",
            min_periods=self.period + 1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        volumes = ctx.volumes
        if len(closes) < self.period + 1:
            return IndicatorResult(
                indicator="mfi",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # Typical price * volume = money flow
        typical = [(h + l + c) / Decimal("3") for h, l, c in zip(highs, lows, closes)]
        money_flow = [t * v for t, v in zip(typical, volumes)]

        values: list[Decimal] = []
        for i in range(self.period, len(money_flow)):
            positive = DECIMAL_ZERO
            negative = DECIMAL_ZERO
            for j in range(i - self.period, i):
                if typical[j + 1] > typical[j]:
                    positive += money_flow[j + 1]
                elif typical[j + 1] < typical[j]:
                    negative += money_flow[j + 1]

            if negative == DECIMAL_ZERO:
                values.append(DECIMAL_100)
            else:
                mfi_val = DECIMAL_100 - (DECIMAL_100 / (Decimal("1") + positive / negative))
                values.append(mfi_val)

        return IndicatorResult(
            indicator="mfi",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
            metadata={"period": self.period},
        )
