"""ATR Breakout strategy.

Breakout above/below recent range using ATR as buffer.
Stop: entry - ATR * 2 (long) or entry + ATR * 2 (short).
ATR for position sizing reference.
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
class AtrBreakoutStrategy(BaseStrategy):
    """Breakout strategy with ATR buffer and volatility sizing."""

    lookback_period: int = 20
    atr_period: int = 14
    ema_period: int = 20
    atr_multiplier: Decimal = Decimal("1.5")
    atr_stop_multiplier: Decimal = Decimal("2")
    cooldown_bars: int = 8

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="atr_breakout",
            version="1.0.0",
            description="ATR Breakout with range and volatility sizing",
            category="breakout",
            min_data_periods=max(self.lookback_period, self.atr_period) + 2,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < max(self.lookback_period, self.atr_period) + 2:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))

        # ATR from context
        atr_result = ctx.indicators.get("atr")
        atr_val: Decimal | None = None
        if atr_result and atr_result.values:
            atr_val = atr_result.values[-1]

        if atr_val is None or atr_val <= DECIMAL_ZERO:
            return self._hold(ctx, "No valid ATR data")

        # Recent range high/low
        recent_high = max(close_prices[-self.lookback_period:])
        recent_low = min(close_prices[-self.lookback_period:])

        # Breakout levels
        long_entry_level = recent_high + atr_val * self.atr_multiplier
        short_entry_level = recent_low - atr_val * self.atr_multiplier

        # Stop levels
        long_stop = current_price - atr_val * self.atr_stop_multiplier
        short_stop = current_price + atr_val * self.atr_stop_multiplier

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "atr": atr_val,
            "recent_high": recent_high,
            "recent_low": recent_low,
            "long_entry_level": long_entry_level,
            "short_entry_level": short_entry_level,
            "long_stop": long_stop,
            "short_stop": short_stop,
        }

        # Exit logic
        if has_long:
            if current_price <= long_stop:
                return Signal(
                    strategy="atr_breakout",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Stop loss: price {current_price:.2f} below {long_stop:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In breakout long")

        if has_short:
            if current_price >= short_stop:
                return Signal(
                    strategy="atr_breakout",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Stop loss: price {current_price:.2f} above {short_stop:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In breakout short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: breakout above range with ATR buffer
        if current_price > long_entry_level:
            confidence = SignalConfidence.HIGH if current_price > long_entry_level + atr_val * Decimal("0.5") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="atr_breakout",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Breakout: price {current_price:.2f} > high {recent_high:.2f} + ATR*{self.atr_multiplier} ({long_entry_level:.2f})",
                indicator_values=iv,
            )

        if current_price < short_entry_level:
            confidence = SignalConfidence.HIGH if current_price < short_entry_level - atr_val * Decimal("0.5") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="atr_breakout",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Breakout: price {current_price:.2f} < low {recent_low:.2f} - ATR*{self.atr_multiplier} ({short_entry_level:.2f})",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No breakout (range {recent_low:.2f}-{recent_high:.2f}, ATR {atr_val:.2f})")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="atr_breakout",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
