"""Donchian Breakout — price breaks Donchian channel extremes.

Long: price > Donchian upper channel (20 period high).
Short: price < Donchian lower channel (20 period low).
Exit: price returns to middle.
Confidence: HIGH with above-average volume.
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
class DonchianBreakoutStrategy(BaseStrategy):
    """Donchian Channel Breakout — Turtle Trading style."""

    period: int = 20
    atr_period: int = 14
    stop_loss_atr_mult: Decimal = Decimal("2")
    take_profit_atr_mult: Decimal = Decimal("3")
    cooldown_bars: int = 5
    volume_avg_period: int = 20
    volume_multiplier: Decimal = Decimal("1.5")

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="donchian_breakout",
            version="1.0.0",
            description="Donchian Channel Breakout with volume confirmation",
            category="breakout",
            min_data_periods=self.period + 2,
            tags=("donchian", "breakout"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.period + 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        # ── Extract Donchian from context ────────────────────────
        dc_raw = ctx.indicators.get("donchian")
        if not dc_raw:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Missing donchian indicator result")

        upper_vals = list(dc_raw.extra.get("upper", ()))
        lower_vals = list(dc_raw.extra.get("lower", ()))
        mid_vals = list(dc_raw.values)

        if not upper_vals or not lower_vals or not mid_vals:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "No Donchian values")

        current_price = closes[-1]
        upper = upper_vals[-1]
        lower = lower_vals[-1]
        middle = mid_vals[-1]

        # ── Volume check ─────────────────────────────────────────
        volumes = [c.volume.value for c in ctx.ohlcv]
        avg_volume = sum(volumes[-self.volume_avg_period:]) / Decimal(str(self.volume_avg_period)) if len(volumes) >= self.volume_avg_period else Decimal("0")
        current_volume = volumes[-1] if volumes else Decimal("0")
        vol_above_avg = current_volume > avg_volume * self.volume_multiplier if avg_volume > Decimal("0") else False

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit logic ───────────────────────────────────────────
        if ctx.current_position_side == "LONG" and current_price < middle:
            return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                               f"Price {current_price:.2f} returned below middle {middle:.2f}",
                               indicator_values={"upper": upper, "middle": middle, "lower": lower})

        if ctx.current_position_side == "SHORT" and current_price > middle:
            return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                               f"Price {current_price:.2f} returned above middle {middle:.2f}",
                               indicator_values={"upper": upper, "middle": middle, "lower": lower})

        if ctx.current_position_side:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In {ctx.current_position_side}",
                               indicator_values={"upper": upper, "middle": middle, "lower": lower})

        # ── Entry: LONG ──────────────────────────────────────────
        if current_price > upper:
            confidence = SignalConfidence.HIGH if vol_above_avg else SignalConfidence.MEDIUM
            atr_val = self._get_atr(ctx)
            sl = current_price - atr_val * self.stop_loss_atr_mult
            tp = current_price + atr_val * self.take_profit_atr_mult
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"Donchian breakout: {current_price:.2f} > {upper:.2f}{' (high vol)' if vol_above_avg else ''}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        # ── Entry: SHORT ─────────────────────────────────────────
        if current_price < lower:
            confidence = SignalConfidence.HIGH if vol_above_avg else SignalConfidence.MEDIUM
            atr_val = self._get_atr(ctx)
            sl = current_price + atr_val * self.stop_loss_atr_mult
            tp = current_price - atr_val * self.take_profit_atr_mult
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"Donchian breakdown: {current_price:.2f} < {lower:.2f}{' (high vol)' if vol_above_avg else ''}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"upper": upper, "middle": middle, "lower": lower,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"Inside channel ({lower:.2f} - {upper:.2f})",
                           indicator_values={"upper": upper, "middle": middle, "lower": lower})

    # ── Helpers ──────────────────────────────────────────────────

    def _get_atr(self, ctx: StrategyContext) -> Decimal:
        atr_raw = ctx.indicators.get("atr")
        if atr_raw and atr_raw.values:
            return atr_raw.values[-1]
        closes = ctx.close_prices
        return closes[-1] * Decimal("0.01") if closes else Decimal("10")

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
            strategy="donchian_breakout",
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
