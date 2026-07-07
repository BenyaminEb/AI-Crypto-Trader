"""MACD indicator."""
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


@dataclass
class MACDIndicator(BaseIndicator):
    """Moving Average Convergence Divergence.

    Standard: fast=12, slow=26, signal=9.
    """

    fast_period: int = 12
    slow_period: int = 26
    signal_period: int = 9

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="macd",
            version="1.0.0",
            description="Moving Average Convergence Divergence",
            category="momentum",
            min_periods=self.slow_period + self.signal_period,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        needed = self.slow_period + self.signal_period
        if len(closes) < needed:
            return IndicatorResult(
                indicator="macd",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        fast_ema = emma(closes, self.fast_period)
        slow_ema = emma(closes, self.slow_period)

        # MACD line = fast_ema - slow_ema (aligned from slow_period)
        offset = self.slow_period - self.fast_period
        macd_line = [fast - slow for fast, slow in zip(fast_ema[offset:], slow_ema)]

        if len(macd_line) < self.signal_period:
            return IndicatorResult(
                indicator="macd",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        signal_line = emma(macd_line, self.signal_period)
        histogram = macd_line[:len(signal_line)]
        aligned_macd = macd_line[-len(signal_line):]
        hist_values = [m - s for m, s in zip(aligned_macd, signal_line)]

        return IndicatorResult(
            indicator="macd",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(aligned_macd),
            extra={
                "signal": tuple(signal_line),
                "histogram": tuple(hist_values),
            },
            metadata={
                "fast_period": self.fast_period,
                "slow_period": self.slow_period,
                "signal_period": self.signal_period,
            },
        )
