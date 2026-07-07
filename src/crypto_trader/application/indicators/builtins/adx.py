"""Average Directional Index indicator."""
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
class ADXIndicator(BaseIndicator):
    """Average Directional Index — trend strength."""

    period: int = 14

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="adx",
            version="1.0.0",
            description="Average Directional Index",
            category="trend",
            min_periods=self.period * 2 + 1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        needed = self.period * 2 + 1
        if len(closes) < needed:
            return IndicatorResult(
                indicator="adx",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # True Range
        tr_values: list[Decimal] = []
        # +DM and -DM
        plus_dm: list[Decimal] = []
        minus_dm: list[Decimal] = []

        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
            tr_values.append(tr)

            up_move = highs[i] - highs[i - 1]
            down_move = lows[i - 1] - lows[i]

            if up_move > down_move and up_move > DECIMAL_ZERO:
                plus_dm.append(up_move)
            else:
                plus_dm.append(DECIMAL_ZERO)

            if down_move > up_move and down_move > DECIMAL_ZERO:
                minus_dm.append(down_move)
            else:
                minus_dm.append(DECIMAL_ZERO)

        # Wilder's smoothing
        def wilder_smooth(values: list[Decimal], period: int) -> list[Decimal]:
            result: list[Decimal] = []
            initial = sum(values[:period]) / Decimal(str(period))
            result.append(initial)
            for v in values[period:]:
                smoothed = (result[-1] * (Decimal(str(period)) - Decimal("1")) + v) / Decimal(str(period))
                result.append(smoothed)
            return result

        smoothed_tr = wilder_smooth(tr_values, self.period)
        smoothed_plus = wilder_smooth(plus_dm, self.period)
        smoothed_minus = wilder_smooth(minus_dm, self.period)

        # +DI and -DI
        plus_di: list[Decimal] = []
        minus_di: list[Decimal] = []
        dx_values: list[Decimal] = []

        for s_tr, s_p, s_m in zip(smoothed_tr, smoothed_plus, smoothed_minus):
            if s_tr == DECIMAL_ZERO:
                plus_di.append(DECIMAL_ZERO)
                minus_di.append(DECIMAL_ZERO)
                dx_values.append(DECIMAL_ZERO)
            else:
                pdi = DECIMAL_100 * s_p / s_tr
                mdi = DECIMAL_100 * s_m / s_tr
                plus_di.append(pdi)
                minus_di.append(mdi)
                diff = abs(pdi - mdi)
                total = pdi + mdi
                dx_values.append(DECIMAL_100 * diff / total if total > DECIMAL_ZERO else DECIMAL_ZERO)

        # ADX = smoothed DX
        if len(dx_values) < self.period:
            return IndicatorResult(
                indicator="adx",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        adx_values = wilder_smooth(dx_values, self.period)

        return IndicatorResult(
            indicator="adx",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(adx_values),
            extra={
                "plus_di": tuple(plus_di[-len(adx_values):]),
                "minus_di": tuple(minus_di[-len(adx_values):]),
            },
            metadata={"period": self.period},
        )
