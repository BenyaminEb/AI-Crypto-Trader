"""SuperTrend — trend following with ATR-based trailing stop.

Long: SuperTrend flips bullish (close > supertrend).
Short: SuperTrend flips bearish (close < supertrend).
Exit: SuperTrend flips opposite.
Trailing stop follows supertrend line.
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


@dataclass
class SuperTrendStrategy(BaseStrategy):
    """SuperTrend Following with trailing stop."""

    period: int = 10
    multiplier: Decimal = Decimal("3")
    cooldown_bars: int = 3

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="supertrend_strategy",
            version="1.0.0",
            description="SuperTrend Following with trailing stop",
            category="trend_following",
            min_data_periods=self.period + 2,
            tags=("supertrend", "trend_following"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.period + 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        # ── Extract SuperTrend from context ──────────────────────
        st_raw = ctx.indicators.get("supertrend")
        if not st_raw:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Missing supertrend indicator result")

        st_vals = list(st_raw.values)
        dir_vals = list(st_raw.extra.get("direction", ()))

        if len(st_vals) < 2 or len(dir_vals) < 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough SuperTrend data")

        current_price = closes[-1]
        current_st = st_vals[-1]
        current_dir = dir_vals[-1]
        prev_dir = dir_vals[-2]

        is_bullish = current_dir > Decimal("0")
        is_bearish = current_dir < Decimal("0")
        flipped_bullish = prev_dir <= Decimal("0") and current_dir > Decimal("0")
        flipped_bearish = prev_dir >= Decimal("0") and current_dir < Decimal("0")

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit: flip opposite ──────────────────────────────────
        if ctx.current_position_side == "LONG" and flipped_bearish:
            return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                               f"SuperTrend flipped bearish (ST={current_st:.2f})",
                               stop_loss=current_st,
                               indicator_values={"supertrend": current_st, "direction": current_dir})

        if ctx.current_position_side == "SHORT" and flipped_bullish:
            return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                               f"SuperTrend flipped bullish (ST={current_st:.2f})",
                               stop_loss=current_st,
                               indicator_values={"supertrend": current_st, "direction": current_dir})

        # ── In position: trailing stop follows supertrend line ───
        if ctx.current_position_side == "LONG":
            # Trailing stop is the supertrend value (lower band when bullish)
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.HIGH,
                               f"In LONG, trailing ST={current_st:.2f}",
                               stop_loss=current_st,
                               indicator_values={"supertrend": current_st, "direction": current_dir})

        if ctx.current_position_side == "SHORT":
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.HIGH,
                               f"In SHORT, trailing ST={current_st:.2f}",
                               stop_loss=current_st,
                               indicator_values={"supertrend": current_st, "direction": current_dir})

        # ── Entry: flip ──────────────────────────────────────────
        if flipped_bullish:
            confidence = SignalConfidence.HIGH if self.multiplier >= Decimal("3") else SignalConfidence.MEDIUM
            # Trailing stop is the supertrend (lower band in uptrend)
            sl = current_st
            tp = current_price + (current_price - sl) * Decimal("2")  # 2:1 reward
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"SuperTrend flipped bullish (ST={current_st:.2f})",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"supertrend": current_st, "direction": current_dir})

        if flipped_bearish:
            confidence = SignalConfidence.HIGH if self.multiplier >= Decimal("3") else SignalConfidence.MEDIUM
            sl = current_st
            tp = current_price - (sl - current_price) * Decimal("2")
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"SuperTrend flipped bearish (ST={current_st:.2f})",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"supertrend": current_st, "direction": current_dir})

        trend = "bullish" if is_bullish else "bearish"
        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.LOW,
                           f"SuperTrend {trend} (no flip)",
                           indicator_values={"supertrend": current_st, "direction": current_dir})

    # ── Helpers ──────────────────────────────────────────────────

    def _recent_entry(self, ctx: StrategyContext, side: str, bars: int) -> bool:
        target = f"ENTRY_{side}"
        for d in reversed(ctx.decision_history):
            if d == target:
                return True
        return False

    def _signal(self, ctx: StrategyContext, decision: TradingDecision,
                confidence: SignalConfidence, reason: str,
                stop_loss: Decimal | None = None,
                take_profit: Decimal | None = None,
                indicator_values: dict[str, Decimal] | None = None) -> Signal:
        price = ctx.close_prices[-1] if ctx.close_prices else None
        vals = dict(indicator_values or {})
        if stop_loss is not None:
            vals["stop_loss"] = stop_loss
        if take_profit is not None:
            vals["take_profit"] = take_profit
        return Signal(
            strategy="supertrend_strategy",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=decision,
            confidence=confidence,
            price=price,
            reason=reason,
            indicator_values=vals,
            timestamp=ctx.timestamp,
        )
