"""Stochastic RSI indicator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.builtins.math import highest, lowest

DECIMAL_ZERO = Decimal("0")
DECIMAL_100 = Decimal("100")


@dataclass
class StochasticRSIIndicator(BaseIndicator):
    """Stochastic RSI — RSI applied to stochastic formula."""

    rsi_period: int = 14
    stoch_period: int = 14
    k_period: int = 3
    d_period: int = 3

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="stoch_rsi",
            version="1.0.0",
            description="Stochastic RSI",
            category="momentum",
            min_periods=self.rsi_period + self.stoch_period + self.k_period + 1,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        min_data = self.rsi_period + self.stoch_period + self.k_period + 1
        if len(closes) < min_data:
            return IndicatorResult(
                indicator="stoch_rsi",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # Calculate RSI first
        deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
        gains = [d if d > DECIMAL_ZERO else DECIMAL_ZERO for d in deltas]
        losses = [-d if d < DECIMAL_ZERO else DECIMAL_ZERO for d in deltas]

        alpha = Decimal("1") / Decimal(str(self.rsi_period))
        avg_gain = sum(gains[:self.rsi_period]) / Decimal(str(self.rsi_period))
        avg_loss = sum(losses[:self.rsi_period]) / Decimal(str(self.rsi_period))

        rsi_values: list[Decimal] = []
        for g, l in zip(gains[self.rsi_period - 1:], losses[self.rsi_period - 1:]):
            avg_gain = (avg_gain * (Decimal(str(self.rsi_period)) - Decimal("1")) + g) / Decimal(str(self.rsi_period))
            avg_loss = (avg_loss * (Decimal(str(self.rsi_period)) - Decimal("1")) + l) / Decimal(str(self.rsi_period))
            if avg_loss == DECIMAL_ZERO:
                rsi_values.append(DECIMAL_100)
            else:
                rs = avg_gain / avg_loss
                rsi_values.append(DECIMAL_100 - (DECIMAL_100 / (Decimal("1") + rs)))

        if len(rsi_values) < self.stoch_period:
            return IndicatorResult(
                indicator="stoch_rsi",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        # Stochastic on RSI
        k_values: list[Decimal] = []
        for i in range(len(rsi_values) - self.stoch_period + 1):
            window = rsi_values[i : i + self.stoch_period]
            high = max(window)
            low = min(window)
            rsi_val = rsi_values[i + self.stoch_period - 1]
            if high == low:
                k_values.append(DECIMAL_100)
            else:
                k_raw = (rsi_val - low) / (high - low)
                k_values.append(k_raw)

        # Smooth %K
        def smooth(values: list[Decimal], period: int) -> list[Decimal]:
            if len(values) < period:
                return []
            result: list[Decimal] = []
            for i in range(len(values) - period + 1):
                result.append(sum(values[i : i + period]) / Decimal(str(period)))
            return result

        k_smooth = smooth(k_values, self.k_period)
        if not k_smooth:
            return IndicatorResult(
                indicator="stoch_rsi",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        d_smooth = smooth(k_smooth, self.d_period) if len(k_smooth) >= self.d_period else []

        return IndicatorResult(
            indicator="stoch_rsi",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(k_smooth),
            extra={"d": tuple(d_smooth)} if d_smooth else {},
            metadata={
                "rsi_period": self.rsi_period,
                "stoch_period": self.stoch_period,
                "k_period": self.k_period,
                "d_period": self.d_period,
            },
        )
