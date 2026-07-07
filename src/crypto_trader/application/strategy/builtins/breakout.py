"""Breakout — price breaks above/below recent range with volume confirmation.

Long: price breaks above recent range high.
Short: price breaks below recent range low.
Volume confirmation: current volume > avg volume * multiplier.
Exit: price returns to range midpoint.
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
class BreakoutStrategy(BaseStrategy):
    """Price Breakout with volume confirmation."""

    lookback: int = 20
    atr_period: int = 14
    stop_loss_atr_mult: Decimal = Decimal("2")
    take_profit_atr_mult: Decimal = Decimal("3")
    cooldown_bars: int = 5
    volume_avg_period: int = 20
    volume_multiplier: Decimal = Decimal("1.5")

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="breakout",
            version="1.0.0",
            description="Price Breakout with volume confirmation",
            category="breakout",
            min_data_periods=self.lookback + 2,
            tags=("breakout", "volume"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.lookback + 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        current_price = closes[-1]

        # ── Compute range from actual high/low ───────────────────
        if len(ctx.ohlcv) >= self.lookback + 1:
            lookback_slice = ctx.ohlcv[-(self.lookback + 1):-1]  # exclude current
            recent_highs = [c.high.value for c in lookback_slice]
            recent_lows = [c.low.value for c in lookback_slice]
            recent_high = max(recent_highs)
            recent_low = min(recent_lows)
        else:
            recent_high = max(closes[:-1]) if len(closes) > 1 else closes[-1]
            recent_low = min(closes[:-1]) if len(closes) > 1 else closes[-1]

        range_midpoint = (recent_high + recent_low) / Decimal("2")

        # ── Volume confirmation ──────────────────────────────────
        volumes = [c.volume.value for c in ctx.ohlcv]
        current_volume = volumes[-1] if volumes else Decimal("0")
        avg_volume = Decimal("0")
        if len(volumes) >= self.volume_avg_period:
            avg_volume = sum(volumes[-self.volume_avg_period:]) / Decimal(str(self.volume_avg_period))
        vol_confirmed = current_volume > avg_volume * self.volume_multiplier if avg_volume > Decimal("0") else False

        # ── Also check SMA volume average from context ───────────
        sma_raw = ctx.indicators.get("sma")
        if sma_raw and sma_raw.values and len(volumes) >= self.volume_avg_period:
            pass  # already computed above

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit: price returns to range midpoint ────────────────
        if ctx.current_position_side == "LONG" and current_price <= range_midpoint:
            return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                               f"Price {current_price:.2f} returned to midpoint {range_midpoint:.2f}",
                               indicator_values={"range_high": recent_high, "range_low": recent_low,
                                                  "midpoint": range_midpoint,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        if ctx.current_position_side == "SHORT" and current_price >= range_midpoint:
            return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                               f"Price {current_price:.2f} returned to midpoint {range_midpoint:.2f}",
                               indicator_values={"range_high": recent_high, "range_low": recent_low,
                                                  "midpoint": range_midpoint,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        if ctx.current_position_side:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In {ctx.current_position_side} (mid={range_midpoint:.2f})",
                               indicator_values={"range_high": recent_high, "range_low": recent_low,
                                                  "midpoint": range_midpoint,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        # ── Entry: LONG ──────────────────────────────────────────
        if current_price > recent_high:
            confidence = SignalConfidence.HIGH if vol_confirmed else SignalConfidence.MEDIUM
            atr_val = self._get_atr(ctx)
            sl = current_price - atr_val * self.stop_loss_atr_mult
            tp = current_price + atr_val * self.take_profit_atr_mult
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"Bullish breakout: {current_price:.2f} > {recent_high:.2f}{' (high vol)' if vol_confirmed else ''}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"range_high": recent_high, "range_low": recent_low,
                                                  "midpoint": range_midpoint, "breakout_level": recent_high,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        # ── Entry: SHORT ─────────────────────────────────────────
        if current_price < recent_low:
            confidence = SignalConfidence.HIGH if vol_confirmed else SignalConfidence.MEDIUM
            atr_val = self._get_atr(ctx)
            sl = current_price + atr_val * self.stop_loss_atr_mult
            tp = current_price - atr_val * self.take_profit_atr_mult
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"Bearish breakdown: {current_price:.2f} < {recent_low:.2f}{' (high vol)' if vol_confirmed else ''}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"range_high": recent_high, "range_low": recent_low,
                                                  "midpoint": range_midpoint, "breakout_level": recent_low,
                                                  "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"Range bound ({recent_low:.2f} - {recent_high:.2f})",
                           indicator_values={"range_high": recent_high, "range_low": recent_low,
                                              "midpoint": range_midpoint,
                                              "volume_ratio": current_volume / avg_volume if avg_volume > Decimal("0") else Decimal("0")})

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
            strategy="breakout",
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
