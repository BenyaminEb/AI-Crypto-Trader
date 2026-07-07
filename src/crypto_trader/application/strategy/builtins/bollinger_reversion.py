"""Bollinger Mean Reversion — touch extremes, revert to middle.

Long: price touches/breaks lower band AND RSI < 30.
Short: price touches/breaks upper band AND RSI > 70.
Exit: price reaches middle band OR RSI crosses neutral.
Only trade when bands wide (volatility > threshold).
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
class BollingerMeanReversionStrategy(BaseStrategy):
    """Bollinger Mean Reversion with RSI confirmation and volatility gate."""

    period: int = 20
    std_dev: Decimal = Decimal("2")
    rsi_period: int = 14
    oversold: int = 30
    overbought: int = 70
    min_band_width_pct: Decimal = Decimal("0.02")  # 2% min band width to trade
    stop_loss_pct: Decimal = Decimal("0.015")
    take_profit_to_mid: bool = True
    cooldown_bars: int = 5

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="bollinger_reversion",
            version="1.0.0",
            description="Bollinger Mean Reversion with RSI and volatility gate",
            category="mean_reversion",
            min_data_periods=self.period + 2,
            tags=("bollinger", "mean_reversion"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.period + 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        # ── Extract Bollinger Bands and RSI from context ─────────
        bb_raw = ctx.indicators.get("bollinger_bands")
        rsi_raw = ctx.indicators.get("rsi")

        if not bb_raw or not rsi_raw:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Missing bollinger_bands or rsi indicator results")

        upper_vals = list(bb_raw.extra.get("upper", ()))
        lower_vals = list(bb_raw.extra.get("lower", ()))
        mid_vals = list(bb_raw.values)
        rsi_vals = list(rsi_raw.values)

        if not upper_vals or not lower_vals or not mid_vals or len(rsi_vals) < 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough Bollinger or RSI data")

        current_price = closes[-1]
        upper = upper_vals[-1]
        lower = lower_vals[-1]
        middle = mid_vals[-1]
        rsi_val = rsi_vals[-1]
        rsi_prev = rsi_vals[-2]

        # ── Volatility gate: check band width ────────────────────
        band_width = (upper - lower) / middle if middle != Decimal("0") else Decimal("0")
        if band_width < self.min_band_width_pct:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               f"Band width {band_width:.4f} < min {self.min_band_width_pct}",
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "rsi": rsi_val, "band_width": band_width})

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit logic ───────────────────────────────────────────
        if ctx.current_position_side == "LONG":
            # Exit: price reached middle OR RSI crossed above 50
            if current_price >= middle or (rsi_prev <= Decimal("50") and rsi_val > Decimal("50")):
                reason = f"Price {current_price:.2f} reached middle {middle:.2f}"
                if rsi_val > Decimal("50"):
                    reason = f"RSI {rsi_val:.1f} crossed above 50"
                return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH, reason,
                                   indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                      "rsi": rsi_val})
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In LONG (price={current_price:.2f}, mid={middle:.2f})",
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "rsi": rsi_val})

        if ctx.current_position_side == "SHORT":
            if current_price <= middle or (rsi_prev >= Decimal("50") and rsi_val < Decimal("50")):
                reason = f"Price {current_price:.2f} reached middle {middle:.2f}"
                if rsi_val < Decimal("50"):
                    reason = f"RSI {rsi_val:.1f} crossed below 50"
                return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH, reason,
                                   indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                      "rsi": rsi_val})
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In SHORT (price={current_price:.2f}, mid={middle:.2f})",
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "rsi": rsi_val})

        # ── Entry logic ──────────────────────────────────────────
        # LONG: price at/below lower band AND RSI oversold
        if current_price <= lower and rsi_val < Decimal(str(self.oversold)):
            confidence = SignalConfidence.HIGH if rsi_val < Decimal("20") else SignalConfidence.MEDIUM
            sl = current_price * (Decimal("1") - self.stop_loss_pct)
            tp = middle * Decimal("0.995")
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"Price {current_price:.2f} at lower band {lower:.2f}, RSI {rsi_val:.1f}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "rsi": rsi_val, "band_width": band_width})

        # SHORT: price at/above upper band AND RSI overbought
        if current_price >= upper and rsi_val > Decimal(str(self.overbought)):
            confidence = SignalConfidence.HIGH if rsi_val > Decimal("80") else SignalConfidence.MEDIUM
            sl = current_price * (Decimal("1") + self.stop_loss_pct)
            tp = middle * Decimal("1.005")
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"Price {current_price:.2f} at upper band {upper:.2f}, RSI {rsi_val:.1f}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "rsi": rsi_val, "band_width": band_width})

        # ── HOLD ─────────────────────────────────────────────────
        position = ""
        if current_price > middle:
            position = "upper half"
        else:
            position = "lower half"
        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"Price {current_price:.2f} in {position} (R={rsi_val:.1f})",
                           indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                              "rsi": rsi_val, "band_width": band_width})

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
            strategy="bollinger_reversion",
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
