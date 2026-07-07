"""Mean Reversion strategy using Bollinger Bands + RSI.

LONG: price below lower band AND RSI < 30 (oversold).
SHORT: price above upper band AND RSI > 70 (overbought).
Exit: price reaches middle band.
Only triggers when ADX < 25 (range-bound market).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
    SignalConfidence,
    StrategyMeta,
    TradingDecision,
)
from crypto_trader.application.strategy.context import StrategyContext

DECIMAL_ZERO = Decimal("0")
DECIMAL_30 = Decimal("30")
DECIMAL_70 = Decimal("70")
DECIMAL_25 = Decimal("25")


@dataclass
class MeanReversionStrategy(BaseStrategy):
    """Bollinger Bands mean reversion with RSI extremes."""

    bb_period: int = 20
    bb_std_dev: Decimal = Decimal("2")
    rsi_period: int = 14
    rsi_oversold: Decimal = DECIMAL_30
    rsi_overbought: Decimal = DECIMAL_70
    adx_max_threshold: Decimal = DECIMAL_25
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="mean_reversion",
            version="1.0.0",
            description="Mean Reversion with Bollinger Bands and RSI",
            category="mean_reversion",
            min_data_periods=self.bb_period + 2,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.bb_period + 2:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))

        # Bollinger Bands from context
        bb_result = ctx.indicators.get("bollinger_bands")
        if not bb_result or not bb_result.values:
            return self._hold(ctx, "No Bollinger Bands data")

        middle_band = bb_result.values[-1]
        upper_band = bb_result.extra.get("upper", ())[-1] if bb_result.extra.get("upper") else None
        lower_band = bb_result.extra.get("lower", ())[-1] if bb_result.extra.get("lower") else None

        if upper_band is None or lower_band is None:
            return self._hold(ctx, "Incomplete Bollinger Bands data")

        # RSI from context
        rsi_result = ctx.indicators.get("rsi")
        rsi_val: Decimal | None = None
        if rsi_result and rsi_result.values:
            rsi_val = rsi_result.values[-1]

        # ADX from context — only trade in range-bound markets
        adx_result = ctx.indicators.get("adx")
        adx_val: Decimal | None = None
        if adx_result and adx_result.values:
            adx_val = adx_result.values[-1]

        # Skip if market is trending (ADX too high)
        if adx_val is not None and adx_val > self.adx_max_threshold:
            return self._hold(ctx, f"Trending market (ADX {adx_val:.1f} > {self.adx_max_threshold})")

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "middle_band": middle_band,
            "upper_band": upper_band,
            "lower_band": lower_band,
            "rsi": rsi_val or DECIMAL_ZERO,
            "adx": adx_val or DECIMAL_ZERO,
        }

        # Exit: price returns to middle band
        if has_long:
            if current_price >= middle_band:
                return Signal(
                    strategy="mean_reversion",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Price {current_price:.2f} returned to middle band {middle_band:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In mean reversion long")

        if has_short:
            if current_price <= middle_band:
                return Signal(
                    strategy="mean_reversion",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Price {current_price:.2f} returned to middle band {middle_band:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In mean reversion short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: price beyond bands + RSI extreme
        below_lower = current_price < lower_band
        above_upper = current_price > upper_band
        oversold = rsi_val is not None and rsi_val < self.rsi_oversold
        overbought = rsi_val is not None and rsi_val > self.rsi_overbought

        if below_lower and oversold:
            confidence = SignalConfidence.HIGH if rsi_val is not None and rsi_val < Decimal("25") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="mean_reversion",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Price below lower band, RSI {rsi_val:.1f} oversold",
                indicator_values=iv,
            )

        if above_upper and overbought:
            confidence = SignalConfidence.HIGH if rsi_val is not None and rsi_val > Decimal("75") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="mean_reversion",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Price above upper band, RSI {rsi_val:.1f} overbought",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No reversion signal (price/bands/rsi)")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="mean_reversion",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
