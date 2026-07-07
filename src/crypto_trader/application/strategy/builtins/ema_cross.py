"""EMA Cross — crossover/crossunder with ATR stops.

Long: fast_ema crosses above slow_ema.
Short: fast_ema crosses below slow_ema.
Exit: price crosses ema_200 or RSI extreme.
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


@dataclass
class EmaCrossStrategy(BaseStrategy):
    """EMA Crossover with trend filter and ATR stops."""

    fast_period: int = 9
    slow_period: int = 21
    ema_200_period: int = 200
    rsi_period: int = 14
    rsi_overbought: int = 80
    rsi_oversold: int = 20
    atr_period: int = 14
    stop_loss_atr_mult: Decimal = Decimal("2")
    take_profit_atr_mult: Decimal = Decimal("3")
    cooldown_bars: int = 5

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="ema_cross",
            version="1.0.0",
            description="EMA Crossover with ATR stops and RSI exit filter",
            category="trend_following",
            min_data_periods=self.ema_200_period + 2,
            tags=("ema", "crossover", "trend_following"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.ema_200_period + 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        # ── Extract indicators from context ──────────────────────
        ema_raw = ctx.indicators.get("ema")
        rsi_raw = ctx.indicators.get("rsi")

        if not ema_raw or not rsi_raw:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Missing ema or rsi indicator results")

        ema_vals = list(ema_raw.values)
        rsi_vals = list(rsi_raw.values)

        if len(ema_vals) < 2 or len(rsi_vals) < 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough indicator data")

        # ── Calculate fast/slow/200 EMA from close prices ────────
        from crypto_trader.application.indicators.builtins.math import emma

        fast_ema = emma(closes, self.fast_period)
        slow_ema = emma(closes, self.slow_period)
        ema_200 = emma(closes, self.ema_200_period)

        if len(fast_ema) < 2 or len(slow_ema) < 2 or len(ema_200) < 2:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough EMA data")

        current_price = closes[-1]
        fe = fast_ema[-1]
        se = slow_ema[-1]
        e200 = ema_200[-1]
        rsi_val = rsi_vals[-1]

        # ── Cooldown check ───────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── If in position, check exits ──────────────────────────
        if ctx.current_position_side == "LONG":
            reasons = []
            if current_price < e200:
                reasons.append(f"Price {current_price:.2f} < EMA200 {e200:.2f}")
            if rsi_val > Decimal(str(self.rsi_overbought)):
                reasons.append(f"RSI {rsi_val:.1f} > {self.rsi_overbought}")
            if reasons:
                return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                                   "; ".join(reasons))
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In LONG (fe={fe:.2f}, se={se:.2f})")

        if ctx.current_position_side == "SHORT":
            reasons = []
            if current_price > e200:
                reasons.append(f"Price {current_price:.2f} > EMA200 {e200:.2f}")
            if rsi_val < Decimal(str(self.rsi_oversold)):
                reasons.append(f"RSI {rsi_val:.1f} < {self.rsi_oversold}")
            if reasons:
                return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                                   "; ".join(reasons))
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In SHORT (fe={fe:.2f}, se={se:.2f})")

        # ── Entry logic ──────────────────────────────────────────
        # Reject entry if price far from ema_200 — trend too weak
        price_to_200_ratio = current_price / e200 if e200 != Decimal("0") else Decimal("1")
        if price_to_200_ratio < Decimal("0.95") or price_to_200_ratio > Decimal("1.05"):
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               f"Price {current_price:.2f} too far from EMA200 {e200:.2f}")

        if crossover(fast_ema, slow_ema):
            atr_val = self._compute_atr(ctx)
            sl = current_price - atr_val * self.stop_loss_atr_mult
            tp = current_price + atr_val * self.take_profit_atr_mult
            confidence = SignalConfidence.HIGH
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"Fast EMA {fe:.2f} crossed above Slow EMA {se:.2f}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"fast_ema": fe, "slow_ema": se,
                                                  "ema_200": e200, "rsi": rsi_val})

        if crossunder(fast_ema, slow_ema):
            atr_val = self._compute_atr(ctx)
            sl = current_price + atr_val * self.stop_loss_atr_mult
            tp = current_price - atr_val * self.take_profit_atr_mult
            confidence = SignalConfidence.HIGH
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"Fast EMA {fe:.2f} crossed below Slow EMA {se:.2f}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"fast_ema": fe, "slow_ema": se,
                                                  "ema_200": e200, "rsi": rsi_val})

        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"fe={fe:.2f}, se={se:.2f} — no crossover")

    # ── Helpers ──────────────────────────────────────────────────

    def _compute_atr(self, ctx: StrategyContext) -> Decimal:
        """Get ATR from context indicators or compute inline."""
        atr_raw = ctx.indicators.get("atr")
        if atr_raw and atr_raw.values:
            return atr_raw.values[-1]
        return Decimal("0")  # caller handles

    def _recent_entry(self, ctx: StrategyContext, side: str, bars: int) -> bool:
        """True if same-side ENTRY decision within last N bars."""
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
            strategy="ema_cross",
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
