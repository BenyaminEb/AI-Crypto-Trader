"""Relative Strength Index indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import emma

DECIMAL_ZERO = Decimal("0")
DECIMAL_100 = Decimal("100")


@dataclass
class RSIIndicator(BaseIndicator):
    """Relative Strength Index.

    Uses Wilder's smoothing (RMA = EMA with alpha = 1/period).
    """

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="rsi",
            version="1.0.0",
            description="Relative Strength Index",
            category="momentum",
            min_periods=self.period + 1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        if len(closes) < self.period + 1:
            return IndicatorResult(
                indicator="rsi",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # Price changes
        deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
        gains = [d if d > DECIMAL_ZERO else DECIMAL_ZERO for d in deltas]
        losses = [-d if d < DECIMAL_ZERO else DECIMAL_ZERO for d in deltas]

        # Wilder's RMA = EMA with alpha = 1/period
        alpha = Decimal("1") / Decimal(str(self.period))

        # Initial average
        avg_gain = sum(gains[:self.period]) / Decimal(str(self.period))
        avg_loss = sum(losses[:self.period]) / Decimal(str(self.period))

        rsi_values: list[Decimal] = []
        if avg_loss == DECIMAL_ZERO:
            rsi_values.append(DECIMAL_100)
        else:
            rs = avg_gain / avg_loss
            rsi_values.append(DECIMAL_100 - (DECIMAL_100 / (Decimal("1") + rs)))

        for g, l in zip(gains[self.period:], losses[self.period:]):
            avg_gain = (avg_gain * (Decimal(str(self.period)) - Decimal("1")) + g) / Decimal(str(self.period))
            avg_loss = (avg_loss * (Decimal(str(self.period)) - Decimal("1")) + l) / Decimal(str(self.period))
            if avg_loss == DECIMAL_ZERO:
                rsi_values.append(DECIMAL_100)
            else:
                rs = avg_gain / avg_loss
                rsi_values.append(DECIMAL_100 - (DECIMAL_100 / (Decimal("1") + rs)))

        return IndicatorResult(
            indicator="rsi",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(rsi_values),
            metadata={"period": self.period, "overbought": 70, "oversold": 30},
        )
