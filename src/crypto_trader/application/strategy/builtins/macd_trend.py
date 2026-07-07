"""MACD Trend — trend following with histogram acceleration.

Long: MACD > signal AND histogram increasing AND price > SMA_200.
Short: MACD < signal AND histogram decreasing AND price < SMA_200.
Exit: MACD crossover opposite direction.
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
class MacdTrendStrategy(BaseStrategy):
    """MACD Trend Following with SMA trend filter."""

    fast_period: int = 12
    slow_period: int = 26
    signal_period: int = 9
    sma_200_period: int = 200
    atr_period: int = 14
    stop_loss_atr_mult: Decimal = Decimal("2")
    take_profit_atr_mult: Decimal = Decimal("3")
    cooldown_bars: int = 5

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="macd_trend",
            version="1.0.0",
            description="MACD Trend Following with histogram confirmation",
            category="trend_following",
            min_data_periods=self.slow_period + self.signal_period + 1,
            tags=("macd", "trend_following"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        needed = self.slow_period + self.signal_period + 1
        if len(closes) < needed:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        # ── Extract MACD and SMA from context ────────────────────
        macd_raw = ctx.indicators.get("macd")
        sma_raw = ctx.indicators.get("sma")

        if not macd_raw or not sma_raw:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Missing macd or sma indicator results")

        macd_vals = list(macd_raw.values)
        signal_vals = list(macd_raw.extra.get("signal", ()))
        hist_vals = list(macd_raw.extra.get("histogram", ()))
        sma_vals = list(sma_raw.values)

        if len(macd_vals) < 3 or len(signal_vals) < 3 or len(hist_vals) < 3:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough MACD data")

        if len(sma_vals) < 1:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough SMA data")

        current_price = closes[-1]
        macd_v = macd_vals[-1]
        macd_p = macd_vals[-2]
        signal_v = signal_vals[-1]
        hist_v = hist_vals[-1]
        hist_p = hist_vals[-2]
        sma_200 = sma_vals[-1]

        # ── Compute SMA_200 if needed (SMA context may be different period) ──
        # The ctx.indicators["sma"] might have default period 14. We need 200.
        # Use the raw sma value as trend context, also compute inline if we can.
        if self.sma_200_period > 14 and len(closes) >= self.sma_200_period:
            from crypto_trader.application.indicators.builtins.math import sma
            sma_200_arr = sma(closes, self.sma_200_period)
            if sma_200_arr:
                sma_200 = sma_200_arr[-1]

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit logic: MACD crossover opposite = exit ───────────
        if ctx.current_position_side == "LONG" and crossunder(macd_vals, signal_vals):
            return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                               f"MACD crossed below signal (exit LONG)")

        if ctx.current_position_side == "SHORT" and crossover(macd_vals, signal_vals):
            return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                               f"MACD crossed above signal (exit SHORT)")

        if ctx.current_position_side:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In {ctx.current_position_side}")

        # ── Entry logic ──────────────────────────────────────────
        price_above_sma = current_price > sma_200
        price_below_sma = current_price < sma_200

        # LONG: MACD > signal, histogram increasing, price > SMA_200
        if macd_v > signal_v and hist_v > hist_p and price_above_sma:
            confidence = SignalConfidence.HIGH if hist_v > hist_p * Decimal("1.1") else SignalConfidence.MEDIUM
            atr_val = self._get_atr(ctx)
            sl = current_price - atr_val * self.stop_loss_atr_mult
            tp = current_price + atr_val * self.take_profit_atr_mult
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"MACD bullish (macd={macd_v:.2f}, signal={signal_v:.2f}, hist↑)",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"macd": macd_v, "signal": signal_v,
                                                  "histogram": hist_v, "sma_200": sma_200})

        # SHORT: MACD < signal, histogram decreasing, price < SMA_200
        if macd_v < signal_v and hist_v < hist_p and price_below_sma:
            confidence = SignalConfidence.HIGH if hist_v < hist_p * Decimal("0.9") else SignalConfidence.MEDIUM
            atr_val = self._get_atr(ctx)
            sl = current_price + atr_val * self.stop_loss_atr_mult
            tp = current_price - atr_val * self.take_profit_atr_mult
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"MACD bearish (macd={macd_v:.2f}, signal={signal_v:.2f}, hist↓)",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"macd": macd_v, "signal": signal_v,
                                                  "histogram": hist_v, "sma_200": sma_200})

        # ── Describe current state ───────────────────────────────
        if macd_v > signal_v:
            direction = "bullish"
        else:
            direction = "bearish"
        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"MACD {direction} (macd={macd_v:.2f}, signal={signal_v:.2f})",
                           indicator_values={"macd": macd_v, "signal": signal_v,
                                              "histogram": hist_v, "sma_200": sma_200})

    # ── Helpers ──────────────────────────────────────────────────

    def _get_atr(self, ctx: StrategyContext) -> Decimal:
        atr_raw = ctx.indicators.get("atr")
        if atr_raw and atr_raw.values:
            return atr_raw.values[-1]
        # fallback: 1% of current price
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
            strategy="macd_trend",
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
