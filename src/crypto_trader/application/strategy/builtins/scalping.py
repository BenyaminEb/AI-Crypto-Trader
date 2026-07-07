"""Scalping strategy for fast timeframes (1m, 5m).

Uses short EMAs (5, 13) with RSI for quick entries/exits.
Tight stops, small targets. No position held long.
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
DECIMAL_55 = Decimal("55")
DECIMAL_45 = Decimal("45")
DECIMAL_70 = Decimal("70")
DECIMAL_30 = Decimal("30")
DECIMAL_0_5PCT = Decimal("0.005")
DECIMAL_0_3PCT = Decimal("0.003")


@dataclass
class ScalpingStrategy(BaseStrategy):
    """Fast scalping strategy for low timeframes."""

    fast_ema_period: int = 5
    slow_ema_period: int = 13
    rsi_period: int = 7
    rsi_long_min: Decimal = DECIMAL_55
    rsi_short_max: Decimal = DECIMAL_45
    rsi_overbought: Decimal = DECIMAL_70
    rsi_oversold: Decimal = DECIMAL_30
    target_profit_pct: Decimal = DECIMAL_0_5PCT
    stop_loss_pct: Decimal = DECIMAL_0_3PCT
    cooldown_bars: int = 3

    _last_signal_bar: int = -100
    _entry_price: Decimal | None = None

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="scalping",
            version="1.0.0",
            description="Scalping on fast timeframes with short EMAs and RSI",
            category="scalping",
            min_data_periods=self.slow_ema_period + 2,
            tags=("fast", "1m", "5m"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.slow_ema_period + 2:
            return self._hold(ctx, "Not enough data")

        # Calculate EMAs
        from crypto_trader.application.indicators.builtins.math import emma
        fast_ema = list(emma(close_prices, self.fast_ema_period))
        slow_ema = list(emma(close_prices, self.slow_ema_period))

        offset = self.slow_ema_period - self.fast_ema_period
        if offset > 0:
            fast_ema = fast_ema[offset:]
        min_len = min(len(fast_ema), len(slow_ema))
        fast_ema = fast_ema[-min_len:]
        slow_ema = slow_ema[-min_len:]

        if len(fast_ema) < 2:
            return self._hold(ctx, "Not enough EMA data")

        # RSI from context
        rsi_result = ctx.indicators.get("rsi")
        rsi_val: Decimal | None = None
        if rsi_result and rsi_result.values:
            rsi_val = rsi_result.values[-1]

        current_price = Decimal(str(close_prices[-1]))
        fast_val = fast_ema[-1]
        slow_val = slow_ema[-1]

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "fast_ema": fast_val,
            "slow_ema": slow_val,
            "rsi": rsi_val or DECIMAL_ZERO,
            "price": current_price,
        }

        # Exit logic for open positions
        if has_long and self._entry_price is not None:
            profit_pct = (current_price - self._entry_price) / self._entry_price
            if profit_pct >= self.target_profit_pct:
                return self._exit_long(ctx, f"Target {self.target_profit_pct*100:.1f}% hit", iv)
            if profit_pct <= -self.stop_loss_pct:
                return self._exit_long(ctx, f"Stop loss {self.stop_loss_pct*100:.1f}% hit", iv)
            if crossunder(fast_ema, slow_ema):
                return self._exit_long(ctx, "EMA bearish cross", iv)
            return self._hold(ctx, "In long scalping position")

        if has_short and self._entry_price is not None:
            profit_pct = (self._entry_price - current_price) / self._entry_price
            if profit_pct >= self.target_profit_pct:
                return self._exit_short(ctx, f"Target {self.target_profit_pct*100:.1f}% hit", iv)
            if profit_pct <= -self.stop_loss_pct:
                return self._exit_short(ctx, f"Stop loss {self.stop_loss_pct*100:.1f}% hit", iv)
            if crossover(fast_ema, slow_ema):
                return self._exit_short(ctx, "EMA bullish cross", iv)
            return self._hold(ctx, "In short scalping position")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: EMA cross + RSI direction (not extreme)
        ema_bullish = crossover(fast_ema, slow_ema)
        ema_bearish = crossunder(fast_ema, slow_ema)

        if ema_bullish and rsi_val is not None and self.rsi_long_min <= rsi_val < self.rsi_overbought:
            self._entry_price = current_price
            self._last_signal_bar = n
            confidence = SignalConfidence.MEDIUM if rsi_val > Decimal("60") else SignalConfidence.LOW
            return Signal(
                strategy="scalping",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Scalp long: EMA cross up, RSI {rsi_val:.1f} in range",
                indicator_values=iv,
            )

        if ema_bearish and rsi_val is not None and self.rsi_oversold < rsi_val <= self.rsi_short_max:
            self._entry_price = current_price
            self._last_signal_bar = n
            confidence = SignalConfidence.MEDIUM if rsi_val < Decimal("40") else SignalConfidence.LOW
            return Signal(
                strategy="scalping",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Scalp short: EMA cross down, RSI {rsi_val:.1f} in range",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No scalp signal (EMA {fast_val:.2f}/{slow_val:.2f}, RSI {rsi_val})")

    def _exit_long(self, ctx: StrategyContext, reason: str, iv: dict) -> Signal:
        self._entry_price = None
        return Signal(
            strategy="scalping",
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
        self._entry_price = None
        return Signal(
            strategy="scalping",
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
            strategy="scalping",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
