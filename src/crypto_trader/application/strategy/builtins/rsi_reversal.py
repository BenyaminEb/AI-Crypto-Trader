"""RSI Reversal — oversold/overbought with support/resistance.

Long: RSI < 30 AND price at support OR bullish divergence.
Short: RSI > 70 AND price at resistance OR bearish divergence.
Exit: RSI crosses opposite extreme.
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
class RsiReversalStrategy(BaseStrategy):
    """RSI Reversal with support/resistance and trend context."""

    rsi_period: int = 14
    oversold: int = 30
    overbought: int = 70
    extreme_oversold: int = 20
    extreme_overbought: int = 80
    sma_period: int = 50
    stop_loss_pct: Decimal = Decimal("0.02")
    take_profit_pct: Decimal = Decimal("0.03")
    cooldown_bars: int = 6
    lookback_swing: int = 20  # bars to find support/resistance

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="rsi_reversal",
            version="1.0.0",
            description="RSI Reversal with support/resistance confirmation",
            category="mean_reversion",
            min_data_periods=max(self.rsi_period, self.lookback_swing) + 2,
            tags=("rsi", "reversal", "mean_reversion"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.meta.min_data_periods:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        # ── Extract RSI and SMA from context ─────────────────────
        rsi_raw = ctx.indicators.get("rsi")
        sma_raw = ctx.indicators.get("sma")

        if not rsi_raw or not sma_raw:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Missing rsi or sma indicator results")

        rsi_vals = list(rsi_raw.values)
        sma_vals = list(sma_raw.values)

        if len(rsi_vals) < 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough RSI data")

        current_price = closes[-1]
        rsi_val = rsi_vals[-1]
        rsi_prev = rsi_vals[-2] if len(rsi_vals) >= 2 else rsi_val

        # ── Trend context from SMA ───────────────────────────────
        sma_val = sma_vals[-1] if sma_vals else current_price
        trend_up = current_price > sma_val
        trend_down = current_price < sma_val

        # ── Support/resistance from recent swing lows/highs ──────
        support_level = self._find_support(closes)
        resistance_level = self._find_resistance(closes)
        near_support = current_price <= support_level * Decimal("1.01")
        near_resistance = current_price >= resistance_level * Decimal("0.99")

        # ── Divergence check ─────────────────────────────────────
        bullish_div = self._bullish_divergence(closes, rsi_vals)
        bearish_div = self._bearish_divergence(closes, rsi_vals)

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit logic ───────────────────────────────────────────
        if ctx.current_position_side == "LONG" and rsi_val > Decimal(str(self.overbought)):
            return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                               f"RSI {rsi_val:.1f} > {self.overbought}")

        if ctx.current_position_side == "SHORT" and rsi_val < Decimal(str(self.oversold)):
            return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                               f"RSI {rsi_val:.1f} < {self.oversold}")

        if ctx.current_position_side:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In {ctx.current_position_side} (RSI={rsi_val:.1f})")

        # ── Entry: LONG ──────────────────────────────────────────
        if rsi_val < Decimal(str(self.oversold)) and (near_support or bullish_div):
            # Only long in uptrend context or strong oversold
            if not trend_up and rsi_val >= Decimal(str(self.extreme_oversold)):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"RSI {rsi_val:.1f} oversold but bearish trend")

            confidence = SignalConfidence.HIGH if rsi_val < Decimal(str(self.extreme_oversold)) else SignalConfidence.MEDIUM
            if bullish_div:
                confidence = SignalConfidence.HIGH

            sl = current_price * (Decimal("1") - self.stop_loss_pct)
            tp = resistance_level * Decimal("0.995")

            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"RSI {rsi_val:.1f} oversold {'+ support' if near_support else ''}{' + divergence' if bullish_div else ''}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"rsi": rsi_val, "sma": sma_val,
                                                  "support": support_level,
                                                  "resistance": resistance_level})

        # ── Entry: SHORT ─────────────────────────────────────────
        if rsi_val > Decimal(str(self.overbought)) and (near_resistance or bearish_div):
            if not trend_down and rsi_val <= Decimal(str(self.extreme_overbought)):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"RSI {rsi_val:.1f} overbought but bullish trend")

            confidence = SignalConfidence.HIGH if rsi_val > Decimal(str(self.extreme_overbought)) else SignalConfidence.MEDIUM
            if bearish_div:
                confidence = SignalConfidence.HIGH

            sl = current_price * (Decimal("1") + self.stop_loss_pct)
            tp = support_level * Decimal("1.005")

            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"RSI {rsi_val:.1f} overbought {'+ resistance' if near_resistance else ''}{' + divergence' if bearish_div else ''}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"rsi": rsi_val, "sma": sma_val,
                                                  "support": support_level,
                                                  "resistance": resistance_level})

        # ── HOLD ─────────────────────────────────────────────────
        if rsi_val < Decimal(str(self.oversold)):
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.LOW,
                               f"RSI {rsi_val:.1f} oversold — waiting for confirmation")
        if rsi_val > Decimal(str(self.overbought)):
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.LOW,
                               f"RSI {rsi_val:.1f} overbought — waiting for confirmation")

        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"RSI {rsi_val:.1f} neutral range")

    # ── Helpers ──────────────────────────────────────────────────

    def _find_support(self, closes: list[Decimal]) -> Decimal:
        """Find nearest support from recent swing lows."""
        lookback = min(self.lookback_swing, len(closes))
        window = closes[-lookback:]
        # Find local minima
        minima = []
        for i in range(1, len(window) - 1):
            if window[i] < window[i - 1] and window[i] < window[i + 1]:
                minima.append(window[i])
        if not minima:
            return min(window)
        # Return the closest support above current price
        current = closes[-1]
        below = [m for m in minima if m <= current]
        return max(below) if below else min(window)

    def _find_resistance(self, closes: list[Decimal]) -> Decimal:
        """Find nearest resistance from recent swing highs."""
        lookback = min(self.lookback_swing, len(closes))
        window = closes[-lookback:]
        maxima = []
        for i in range(1, len(window) - 1):
            if window[i] > window[i - 1] and window[i] > window[i + 1]:
                maxima.append(window[i])
        if not maxima:
            return max(window)
        current = closes[-1]
        above = [m for m in maxima if m >= current]
        return min(above) if above else max(window)

    def _bullish_divergence(self, closes: list[Decimal], rsi_vals: list[Decimal]) -> bool:
        """Price lower low, RSI higher low = bullish divergence."""
        if len(closes) < 6 or len(rsi_vals) < 6:
            return False
        p1, p2 = closes[-5], closes[-1]
        r1, r2 = rsi_vals[-5], rsi_vals[-1]
        return p2 < p1 and r2 > r1

    def _bearish_divergence(self, closes: list[Decimal], rsi_vals: list[Decimal]) -> bool:
        """Price higher high, RSI lower high = bearish divergence."""
        if len(closes) < 6 or len(rsi_vals) < 6:
            return False
        p1, p2 = closes[-5], closes[-1]
        r1, r2 = rsi_vals[-5], rsi_vals[-1]
        return p2 > p1 and r2 < r1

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
            strategy="rsi_reversal",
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
