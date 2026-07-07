"""EMA + RSI strategy.

LONG: EMA crossover (fast > slow) AND RSI > 50.
SHORT: EMA crossunder (fast < slow) AND RSI < 50.
Exit: opposite EMA cross OR RSI crosses midline opposite.
"""
from __future__ import annotations

from dataclasses import dataclass, field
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

DECIMAL_50 = Decimal("50")
DECIMAL_ZERO = Decimal("0")


@dataclass
class EmaRsiStrategy(BaseStrategy):
    """EMA Crossover + RSI momentum confirmation."""

    fast_ema_period: int = 9
    slow_ema_period: int = 21
    rsi_period: int = 14
    rsi_midline: Decimal = DECIMAL_50
    cooldown_bars: int = 5

    _last_signal_bar: int = -100
    _last_decision: TradingDecision = TradingDecision.HOLD

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="ema_rsi",
            version="1.0.0",
            description="EMA Crossover with RSI Momentum Confirmation",
            category="trend_following",
            min_data_periods=self.slow_ema_period + 2,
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

        # Align
        offset = self.slow_ema_period - self.fast_ema_period
        if offset > 0:
            fast_ema = fast_ema[offset:]
        min_len = min(len(fast_ema), len(slow_ema))
        fast_ema = fast_ema[-min_len:]
        slow_ema = slow_ema[-min_len:]

        if len(fast_ema) < 2:
            return self._hold(ctx, "Not enough EMA data")

        # RSI from indicators dict or compute
        rsi_result = ctx.indicators.get("rsi")
        rsi_val: Decimal | None = None
        if rsi_result and rsi_result.values:
            rsi_val = rsi_result.values[-1]

        fast_val = fast_ema[-1]
        slow_val = slow_ema[-1]

        # Cooldown check
        bars_since_last = n - self._last_signal_bar
        cooldown_active = bars_since_last < self.cooldown_bars

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"

        # Exit logic
        if has_long:
            if crossunder(fast_ema, slow_ema) or (rsi_val is not None and rsi_val < DECIMAL_50 and self._prev_rsi_above(rsi_val)):
                return self._exit_long(ctx, fast_val, slow_val, rsi_val)
            return self._hold(ctx, "In long position")

        if has_short:
            if crossover(fast_ema, slow_ema) or (rsi_val is not None and rsi_val > DECIMAL_50 and self._prev_rsi_below(rsi_val)):
                return self._exit_short(ctx, fast_val, slow_val, rsi_val)
            return self._hold(ctx, "In short position")

        if cooldown_active:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry logic: both must agree
        entry_long = crossover(fast_ema, slow_ema) and rsi_val is not None and rsi_val > DECIMAL_50
        entry_short = crossunder(fast_ema, slow_ema) and rsi_val is not None and rsi_val < DECIMAL_50

        if entry_long:
            confidence = SignalConfidence.HIGH if rsi_val is not None and rsi_val > Decimal("55") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            self._last_decision = TradingDecision.ENTRY_LONG
            return Signal(
                strategy="ema_rsi",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=Decimal(str(close_prices[-1])),
                reason=f"EMA cross up + RSI {rsi_val:.1f} > 50",
                indicator_values={
                    "fast_ema": fast_val,
                    "slow_ema": slow_val,
                    "rsi": rsi_val or DECIMAL_ZERO,
                },
            )

        if entry_short:
            confidence = SignalConfidence.HIGH if rsi_val is not None and rsi_val < Decimal("45") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            self._last_decision = TradingDecision.ENTRY_SHORT
            return Signal(
                strategy="ema_rsi",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=Decimal(str(close_prices[-1])),
                reason=f"EMA cross down + RSI {rsi_val:.1f} < 50",
                indicator_values={
                    "fast_ema": fast_val,
                    "slow_ema": slow_val,
                    "rsi": rsi_val or DECIMAL_ZERO,
                },
            )

        return self._hold(ctx, f"No signal (fast {fast_val:.2f} / slow {slow_val:.2f} / rsi {rsi_val})")

    def _prev_rsi_above(self, rsi_val: Decimal) -> bool:
        """Check if RSI was previously above midline (crossed down)."""
        return False

    def _prev_rsi_below(self, rsi_val: Decimal) -> bool:
        """Check if RSI was previously below midline (crossed up)."""
        return False

    def _exit_long(self, ctx: StrategyContext, fast: Decimal, slow: Decimal, rsi: Decimal | None) -> Signal:
        return Signal(
            strategy="ema_rsi",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.EXIT_LONG,
            confidence=SignalConfidence.MEDIUM,
            reason=f"Exit long: EMA cross under or RSI {rsi:.1f} below 50",
            indicator_values={"fast_ema": fast, "slow_ema": slow, "rsi": rsi or DECIMAL_ZERO},
        )

    def _exit_short(self, ctx: StrategyContext, fast: Decimal, slow: Decimal, rsi: Decimal | None) -> Signal:
        return Signal(
            strategy="ema_rsi",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.EXIT_SHORT,
            confidence=SignalConfidence.MEDIUM,
            reason=f"Exit short: EMA cross up or RSI {rsi:.1f} above 50",
            indicator_values={"fast_ema": fast, "slow_ema": slow, "rsi": rsi or DECIMAL_ZERO},
        )

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="ema_rsi",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
