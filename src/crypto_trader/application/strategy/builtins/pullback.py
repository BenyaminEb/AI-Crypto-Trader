"""Pullback strategy in established trend.

Trend direction from EMA_200. Pullback entries to EMA_50/EMA_100.
Volume confirmation on pullback rejection.
Exit: opposite signal or trailing stop.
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


@dataclass
class PullbackStrategy(BaseStrategy):
    """Pullback entry in established trend."""

    ema_fast_period: int = 50
    ema_mid_period: int = 100
    ema_slow_period: int = 200
    volume_sma_period: int = 20
    cooldown_bars: int = 8

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="pullback",
            version="1.0.0",
            description="Pullback entry in trend direction",
            category="trend_following",
            min_data_periods=self.ema_slow_period + 2,
            multi_timeframe=True,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.ema_slow_period + 2:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))

        # Calculate EMAs
        from crypto_trader.application.indicators.builtins.math import emma, sma

        # Compute all three EMAs from price data
        ema_50 = list(emma(close_prices, self.ema_fast_period))
        ema_100 = list(emma(close_prices, self.ema_mid_period))
        ema_200 = list(emma(close_prices, self.ema_slow_period))

        if not ema_50 or not ema_100 or not ema_200:
            return self._hold(ctx, "Not enough EMA data")

        ema_50_val = ema_50[-1]
        ema_100_val = ema_100[-1]
        ema_200_val = ema_200[-1]

        # Trend direction from EMA_200
        uptrend = current_price > ema_200_val
        downtrend = current_price < ema_200_val

        # Pullback check: price near EMA_50 or EMA_100 in direction of trend
        near_ema_50 = abs(current_price - ema_50_val) / ema_50_val < Decimal("0.02")
        near_ema_100 = abs(current_price - ema_100_val) / ema_100_val < Decimal("0.02")

        # Volume confirmation
        volumes = [c.volume.value for c in ctx.ohlcv]
        if len(volumes) >= self.volume_sma_period + 1:
            recent_volumes = [Decimal(str(v)) for v in volumes]
            avg_volume = sum(recent_volumes[-self.volume_sma_period:]) / Decimal(str(self.volume_sma_period))
            current_volume = recent_volumes[-1]
            vol_surge = current_volume > avg_volume * Decimal("1.2")
        else:
            avg_volume = DECIMAL_ZERO
            current_volume = DECIMAL_ZERO
            vol_surge = False

        # Candle direction
        last_candle_open = Decimal(str(ctx.ohlcv[-1].open.value))
        last_candle_close = Decimal(str(ctx.ohlcv[-1].close.value))
        bullish_candle = last_candle_close > last_candle_open
        bearish_candle = last_candle_close < last_candle_open

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "ema_50": ema_50_val,
            "ema_100": ema_100_val,
            "ema_200": ema_200_val,
            "volume": current_volume,
            "avg_volume": avg_volume,
        }

        # Exit: opposite signal or trend reversal
        if has_long:
            if current_price < ema_200_val:
                return Signal(
                    strategy="pullback",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason="Exit long: price broke below EMA_200",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In pullback long")

        if has_short:
            if current_price > ema_200_val:
                return Signal(
                    strategy="pullback",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason="Exit short: price broke above EMA_200",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In pullback short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: pullback to EMA in direction of trend
        if uptrend and (near_ema_50 or near_ema_100) and bullish_candle and vol_surge:
            confidence = SignalConfidence.HIGH if near_ema_50 and vol_surge else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="pullback",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Bullish pullback at EMA, volume surge {current_volume/avg_volume:.1f}x avg",
                indicator_values=iv,
            )

        if downtrend and (near_ema_50 or near_ema_100) and bearish_candle and vol_surge:
            confidence = SignalConfidence.HIGH if near_ema_50 and vol_surge else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="pullback",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Bearish pullback at EMA, volume surge {current_volume/avg_volume:.1f}x avg",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No pullback signal (trend {uptrend})")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="pullback",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
