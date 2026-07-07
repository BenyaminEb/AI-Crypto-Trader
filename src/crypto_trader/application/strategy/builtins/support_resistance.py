"""Support & Resistance strategy.

Identifies support/resistance from swing highs/lows.
LONG: price bounces off support with bullish candle.
SHORT: price rejects from resistance with bearish candle.
Exit: breaks through the level.
RSI for confirmation.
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
DECIMAL_50 = Decimal("50")


@dataclass
class SupportResistanceStrategy(BaseStrategy):
    """Support & Resistance bounce strategy."""

    swing_lookback: int = 20
    rsi_period: int = 14
    bounce_zone_pct: Decimal = Decimal("0.01")  # 1% zone around level
    cooldown_bars: int = 8

    _last_signal_bar: int = -100
    _last_level: Decimal | None = None

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="support_resistance",
            version="1.0.0",
            description="Support & Resistance Bounce",
            category="price_action",
            min_data_periods=self.swing_lookback + 5,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        highs = [c.high.value for c in ctx.ohlcv]
        lows = [c.low.value for c in ctx.ohlcv]
        n = len(close_prices)

        if n < self.swing_lookback + 5:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))
        current_high = Decimal(str(highs[-1]))
        current_low = Decimal(str(lows[-1]))
        current_open = Decimal(str(ctx.ohlcv[-1].open.value))

        # Find swing highs and lows in lookback period
        swing_highs: list[Decimal] = []
        swing_lows: list[Decimal] = []

        for i in range(1, self.swing_lookback - 1):
            idx = -(self.swing_lookback - i)
            if idx >= -len(highs):
                h = Decimal(str(highs[idx]))
                h_prev = Decimal(str(highs[idx - 1]))
                h_next = Decimal(str(highs[idx + 1]))
                if h > h_prev and h > h_next:
                    swing_highs.append(h)

                l = Decimal(str(lows[idx]))
                l_prev = Decimal(str(lows[idx - 1]))
                l_next = Decimal(str(lows[idx + 1]))
                if l < l_prev and l < l_next:
                    swing_lows.append(l)

        # Find nearest support (below price) and resistance (above price)
        nearest_support: Decimal | None = None
        nearest_resistance: Decimal | None = None

        for sl in swing_lows:
            if sl < current_price:
                if nearest_support is None or sl > nearest_support:
                    nearest_support = sl

        for sh in swing_highs:
            if sh > current_price:
                if nearest_resistance is None or sh < nearest_resistance:
                    nearest_resistance = sh

        # RSI from context
        rsi_result = ctx.indicators.get("rsi")
        rsi_val: Decimal | None = None
        if rsi_result and rsi_result.values:
            rsi_val = rsi_result.values[-1]

        # Candle direction
        bullish_candle = current_price > current_open
        bearish_candle = current_price < current_open

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "nearest_support": nearest_support or DECIMAL_ZERO,
            "nearest_resistance": nearest_resistance or DECIMAL_ZERO,
            "rsi": rsi_val or DECIMAL_ZERO,
        }

        # Exit: break through level
        if has_long and self._last_level is not None:
            if current_price < self._last_level * (Decimal("1") - self.bounce_zone_pct):
                return Signal(
                    strategy="support_resistance",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Support broken at {self._last_level:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In S/R long")

        if has_short and self._last_level is not None:
            if current_price > self._last_level * (Decimal("1") + self.bounce_zone_pct):
                return Signal(
                    strategy="support_resistance",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Resistance broken at {self._last_level:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In S/R short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: bounce from support/resistance
        if nearest_support is not None:
            near_support = abs(current_price - nearest_support) / nearest_support < self.bounce_zone_pct
            if near_support and bullish_candle and rsi_val is not None and rsi_val > Decimal("30") and rsi_val < DECIMAL_50:
                self._last_level = nearest_support
                self._last_signal_bar = n
                confidence = SignalConfidence.HIGH if rsi_val > Decimal("40") else SignalConfidence.MEDIUM
                return Signal(
                    strategy="support_resistance",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.ENTRY_LONG,
                    confidence=confidence,
                    price=current_price,
                    reason=f"Bounce at support {nearest_support:.2f}, bullish candle, RSI {rsi_val:.1f}",
                    indicator_values=iv,
                )

        if nearest_resistance is not None:
            near_resistance = abs(current_price - nearest_resistance) / nearest_resistance < self.bounce_zone_pct
            if near_resistance and bearish_candle and rsi_val is not None and rsi_val > DECIMAL_50 and rsi_val < Decimal("70"):
                self._last_level = nearest_resistance
                self._last_signal_bar = n
                confidence = SignalConfidence.HIGH if rsi_val < Decimal("60") else SignalConfidence.MEDIUM
                return Signal(
                    strategy="support_resistance",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.ENTRY_SHORT,
                    confidence=confidence,
                    price=current_price,
                    reason=f"Reject at resistance {nearest_resistance:.2f}, bearish candle, RSI {rsi_val:.1f}",
                    indicator_values=iv,
                )

        return self._hold(ctx, f"No S/R signal (support {nearest_support}, resistance {nearest_resistance})")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="support_resistance",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
