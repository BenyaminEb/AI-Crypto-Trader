"""Trend Following strategy using ADX + DI + EMA.

Uses ADX for trend strength (ADX > 25 = trending).
LONG: ADX > 25 AND +DI > -DI AND price > EMA_50.
SHORT: ADX > 25 AND -DI > +DI AND price < EMA_50.
Exit: ADX < 20 OR DI crossover opposite.
Stop loss: recent swing low/high.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crypto_trader.application.indicators.builtins.math import crossover, crossunder
from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
    SignalConfidence,
    StrategyMeta,
    TradingDecision,
)
from crypto_trader.application.strategy.context import StrategyContext

DECIMAL_ZERO = Decimal("0")
DECIMAL_25 = Decimal("25")
DECIMAL_20 = Decimal("20")


@dataclass
class TrendFollowingStrategy(BaseStrategy):
    """ADX + DI trend following strategy."""

    adx_period: int = 14
    ema_period: int = 50
    adx_trend_threshold: Decimal = DECIMAL_25
    adx_exit_threshold: Decimal = DECIMAL_20
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="trend_following",
            version="1.0.0",
            description="ADX + DI Trend Following",
            category="trend_following",
            min_data_periods=self.adx_period * 2 + 5,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.adx_period * 2 + 2:
            return self._hold(ctx, "Not enough data")

        # ADX from context
        adx_result = ctx.indicators.get("adx")
        adx_val: Decimal | None = None
        plus_di: Decimal | None = None
        minus_di: Decimal | None = None

        if adx_result and adx_result.values:
            adx_val = adx_result.values[-1]
            plus_di_series = adx_result.extra.get("plus_di")
            minus_di_series = adx_result.extra.get("minus_di")
            if plus_di_series:
                plus_di = plus_di_series[-1]
            if minus_di_series:
                minus_di = minus_di_series[-1]

        # EMA from context
        ema_result = ctx.indicators.get("ema")
        ema_50: Decimal | None = None
        if ema_result and ema_result.values:
            ema_50 = ema_result.current_value

        # Need at least 2 of each for crossover detection
        adx_series: list[Decimal] = list(adx_result.values) if adx_result and len(adx_result.values) > 1 else []

        current_price = Decimal(str(close_prices[-1]))
        price_above_ema = ema_50 is not None and current_price > ema_50
        price_below_ema = ema_50 is not None and current_price < ema_50

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "adx": adx_val or DECIMAL_ZERO,
            "plus_di": plus_di or DECIMAL_ZERO,
            "minus_di": minus_di or DECIMAL_ZERO,
            "price": current_price,
            "ema_50": ema_50 or DECIMAL_ZERO,
        }

        # Exit logic
        if has_long:
            if adx_val is not None and adx_val < self.adx_exit_threshold:
                return self._exit_long(ctx, f"ADX {adx_val:.1f} fell below {self.adx_exit_threshold}", iv)
            if plus_di is not None and minus_di is not None:
                di_series_p = list(adx_result.extra["plus_di"]) if adx_result and "plus_di" in adx_result.extra else []
                di_series_m = list(adx_result.extra["minus_di"]) if adx_result and "minus_di" in adx_result.extra else []
                if len(di_series_p) >= 2 and len(di_series_m) >= 2 and crossunder([di_series_p[-2], di_series_p[-1]], [di_series_m[-2], di_series_m[-1]]):
                    return self._exit_long(ctx, "DI bearish crossover", iv)
            return self._hold(ctx, "In long position")

        if has_short:
            if adx_val is not None and adx_val < self.adx_exit_threshold:
                return self._exit_short(ctx, f"ADX {adx_val:.1f} fell below {self.adx_exit_threshold}", iv)
            if plus_di is not None and minus_di is not None:
                di_series_p = list(adx_result.extra["plus_di"]) if adx_result and "plus_di" in adx_result.extra else []
                di_series_m = list(adx_result.extra["minus_di"]) if adx_result and "minus_di" in adx_result.extra else []
                if len(di_series_p) >= 2 and len(di_series_m) >= 2 and crossover([di_series_p[-2], di_series_p[-1]], [di_series_m[-2], di_series_m[-1]]):
                    return self._exit_short(ctx, "DI bullish crossover", iv)
            return self._hold(ctx, "In short position")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry logic
        if (
            adx_val is not None
            and plus_di is not None
            and minus_di is not None
            and adx_val > self.adx_trend_threshold
            and plus_di > minus_di
            and price_above_ema
        ):
            confidence = SignalConfidence.HIGH if adx_val > Decimal("30") and plus_di > minus_di * Decimal("1.2") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="trend_following",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Strong uptrend: ADX {adx_val:.1f}, +DI {plus_di:.1f} > -DI {minus_di:.1f}, price above EMA_50",
                indicator_values=iv,
            )

        if (
            adx_val is not None
            and plus_di is not None
            and minus_di is not None
            and adx_val > self.adx_trend_threshold
            and minus_di > plus_di
            and price_below_ema
        ):
            confidence = SignalConfidence.HIGH if adx_val > Decimal("30") and minus_di > plus_di * Decimal("1.2") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="trend_following",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Strong downtrend: ADX {adx_val:.1f}, -DI {minus_di:.1f} > +DI {plus_di:.1f}, price below EMA_50",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No signal (ADX {adx_val}, +DI {plus_di}, -DI {minus_di})")

    def _exit_long(self, ctx: StrategyContext, reason: str, iv: dict) -> Signal:
        return Signal(
            strategy="trend_following",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.EXIT_LONG,
            confidence=SignalConfidence.MEDIUM,
            reason=f"Exit long: {reason}",
            indicator_values=iv,
        )

    def _exit_short(self, ctx: StrategyContext, reason: str, iv: dict) -> Signal:
        return Signal(
            strategy="trend_following",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.EXIT_SHORT,
            confidence=SignalConfidence.MEDIUM,
            reason=f"Exit short: {reason}",
            indicator_values=iv,
        )

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="trend_following",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
