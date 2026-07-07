"""Ichimoku Cloud indicator."""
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
class IchimokuIndicator(BaseIndicator):
    """Ichimoku Cloud — comprehensive trend/strength/support-resistance.

    Standard periods: conversion=9, base=26, lagging=52, displacement=26.
    """

    conversion_period: int = 9
    base_period: int = 26
    lagging_period: int = 52
    displacement: int = 26

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="ichimoku",
            version="1.0.0",
            description="Ichimoku Cloud",
            category="trend",
            min_periods=self.lagging_period + self.displacement,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        highs = ctx.high_prices
        lows = ctx.low_prices
        closes = ctx.close_prices
        needed = self.lagging_period + self.displacement
        if len(closes) < needed:
            return IndicatorResult(
                indicator="ichimoku",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        def mid_point(period: int) -> list[Decimal]:
            result: list[Decimal] = []
            for i in range(len(highs) - period + 1):
                hh = max(highs[i : i + period])
                ll = min(lows[i : i + period])
                result.append((hh + ll) / Decimal("2"))
            return result

        conversion = mid_point(self.conversion_period)
        base = mid_point(self.base_period)

        # Align conversion and base
        offset = self.base_period - self.conversion_period
        aligned_conversion = conversion[offset:] if offset > 0 else conversion
        aligned_base = base

        span_a = [
            (c + b) / Decimal("2")
            for c, b in zip(aligned_conversion, aligned_base)
        ]

        span_b_list = mid_point(self.lagging_period)
        min_len = min(len(span_a), len(span_b_list))

        # Shift forward by displacement
        span_a_shifted = [DECIMAL_ZERO] * self.displacement + span_a[:min_len] if min_len > 0 else []
        span_b_shifted = [DECIMAL_ZERO] * self.displacement + span_b_list[:min_len] if min_len > 0 else []

        return IndicatorResult(
            indicator="ichimoku",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(closes),
            extra={
                "conversion": tuple(conversion),
                "base": tuple(base),
                "span_a": tuple(span_a_shifted),
                "span_b": tuple(span_b_shifted),
            },
            metadata={
                "conversion_period": self.conversion_period,
                "base_period": self.base_period,
                "lagging_period": self.lagging_period,
                "displacement": self.displacement,
            },
        )
