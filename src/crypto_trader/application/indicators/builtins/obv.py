"""On-Balance Volume indicator."""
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
class OBVIndicator(BaseIndicator):
    """On-Balance Volume — volume-based momentum."""

    period: int = 0  # OBV is cumulative

    @property
    def meta(self) -> IndicatorMeta:
        return IndicatorMeta(
            name="obv",
            version="1.0.0",
            description="On-Balance Volume",
            category="volume",
            min_periods=2,
        )

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        closes = ctx.close_prices
        volumes = ctx.volumes
        if len(closes) < 2 or len(volumes) < 2:
            return IndicatorResult(
                indicator="obv",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
            )

        obv = DECIMAL_ZERO
        values: list[Decimal] = [DECIMAL_ZERO]
        for i in range(1, min(len(closes), len(volumes))):
            if closes[i] > closes[i - 1]:
                obv += volumes[i]
            elif closes[i] < closes[i - 1]:
                obv -= volumes[i]
            values.append(obv)

        return IndicatorResult(
            indicator="obv",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            values=tuple(values),
        )
