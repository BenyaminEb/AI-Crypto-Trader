"""Multi Indicator — requires 75%+ indicator agreement before entry.

LONG vote: EMA bullish + RSI > 50 + MACD bullish + price > SMA_200.
SHORT vote: EMA bearish + RSI < 50 + MACD bearish + price < SMA_200.
Entry if >=75% of enabled indicators agree.
Configurable which indicators to include.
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


@dataclass
class MultiIndicatorStrategy(BaseStrategy):
    """Multi-Indicator Confluence with configurable vote weights."""

    fast_ema_period: int = 9
    slow_ema_period: int = 21
    ema_200_period: int = 200
    rsi_period: int = 14
    sma_200_period: int = 200
    fast_macd: int = 12
    slow_macd: int = 26
    signal_macd: int = 9
    consensus_threshold: float = 0.75  # 75%
    use_ema: bool = True
    use_rsi: bool = True
    use_macd: bool = True
    use_sma: bool = True
    stop_loss_pct: Decimal = Decimal("0.02")
    take_profit_pct: Decimal = Decimal("0.03")
    cooldown_bars: int = 5

    @property
    def meta(self) -> StrategyMeta:
        min_periods = 0
        if self.use_ema:
            min_periods = max(min_periods, self.slow_ema_period + 1)
        if self.use_macd:
            min_periods = max(min_periods, self.slow_macd + self.signal_macd)
        if self.use_sma:
            min_periods = max(min_periods, self.sma_200_period)
        min_periods = max(min_periods, self.ema_200_period + 1)
        return StrategyMeta(
            name="multi_indicator",
            version="1.0.0",
            description="Multi-Indicator Confluence (75%+ agreement required)",
            category="composite",
            min_data_periods=min_periods + 2,
            tags=("composite", "confluence"),
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        closes = list(ctx.close_prices)
        if len(closes) < self.meta.min_data_periods:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "Not enough data")

        current_price = closes[-1]

        # ── Extract indicators from context ──────────────────────
        ema_raw = ctx.indicators.get("ema")
        rsi_raw = ctx.indicators.get("rsi")
        macd_raw = ctx.indicators.get("macd")
        sma_raw = ctx.indicators.get("sma")

        # ── Compute EMA signals ──────────────────────────────────
        ema_bullish: bool | None = None
        ema_bearish: bool | None = None
        if self.use_ema and ema_raw and len(ema_raw.values) >= 2:
            from crypto_trader.application.indicators.builtins.math import emma
            fast_ema = emma(closes, self.fast_ema_period)
            slow_ema = emma(closes, self.slow_ema_period)
            ema_200 = emma(closes, self.ema_200_period)
            if len(fast_ema) >= 2 and len(slow_ema) >= 2 and len(ema_200) >= 1:
                fe, fe_p = fast_ema[-1], fast_ema[-2]
                se, se_p = slow_ema[-1], slow_ema[-2]
                e200 = ema_200[-1]
                # Bullish: fast > slow and fast crossed above OR fast > slow and price > EMA200
                ema_bullish = fe > se and current_price > e200
                ema_bearish = fe < se and current_price < e200

        # ── Compute RSI signals ──────────────────────────────────
        rsi_bullish: bool | None = None
        rsi_bearish: bool | None = None
        if self.use_rsi and rsi_raw and len(rsi_raw.values) >= 1:
            rsi_val = rsi_raw.values[-1]
            rsi_bullish = rsi_val > Decimal("50")
            rsi_bearish = rsi_val < Decimal("50")

        # ── Compute MACD signals ─────────────────────────────────
        macd_bullish: bool | None = None
        macd_bearish: bool | None = None
        if self.use_macd and macd_raw and len(macd_raw.values) >= 2:
            macd_vals = list(macd_raw.values)
            signal_vals = list(macd_raw.extra.get("signal", ()))
            if len(macd_vals) >= 1 and len(signal_vals) >= 1:
                macd_v = macd_vals[-1]
                signal_v = signal_vals[-1]
                macd_bullish = macd_v > signal_v
                macd_bearish = macd_v < signal_v

        # ── Compute SMA_200 signal ───────────────────────────────
        sma_bullish: bool | None = None
        sma_bearish: bool | None = None
        if self.use_sma:
            if sma_raw and len(sma_raw.values) >= 1 and sma_raw.metadata.get("period", 0) >= self.sma_200_period:
                sma_val = sma_raw.values[-1]
                sma_bullish = current_price > sma_val
                sma_bearish = current_price < sma_val
            elif len(closes) >= self.sma_200_period:
                from crypto_trader.application.indicators.builtins.math import sma
                sma_arr = sma(closes, self.sma_200_period)
                if sma_arr:
                    sma_bullish = current_price > sma_arr[-1]
                    sma_bearish = current_price < sma_arr[-1]

        # ── Tally votes ──────────────────────────────────────────
        enabled = 0
        long_votes = 0
        short_votes = 0
        details: list[str] = []

        for name, bullish, bearish in [
            ("EMA", ema_bullish, ema_bearish),
            ("RSI", rsi_bullish, rsi_bearish),
            ("MACD", macd_bullish, macd_bearish),
            ("SMA", sma_bullish, sma_bearish),
        ]:
            if bullish is not None:
                enabled += 1
                if bullish:
                    long_votes += 1
                    details.append(f"{name}↑")
                elif bearish:
                    short_votes += 1
                    details.append(f"{name}↓")

        if enabled == 0:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                               "No indicators enabled")

        long_pct = long_votes / enabled
        short_pct = short_votes / enabled

        # ── Cooldown ─────────────────────────────────────────────
        if ctx.current_position_side:
            if self._recent_entry(ctx, ctx.current_position_side, self.cooldown_bars):
                return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                                   f"Cooldown for {ctx.current_position_side}")

        # ── Exit: consensus flips against position ───────────────
        if ctx.current_position_side == "LONG" and short_pct >= long_pct:
            return self._signal(ctx, TradingDecision.EXIT_LONG, SignalConfidence.HIGH,
                               f"Consensus flipped bearish ({', '.join(details)})")

        if ctx.current_position_side == "SHORT" and long_pct >= short_pct:
            return self._signal(ctx, TradingDecision.EXIT_SHORT, SignalConfidence.HIGH,
                               f"Consensus flipped bullish ({', '.join(details)})")

        if ctx.current_position_side:
            return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.MEDIUM,
                               f"In {ctx.current_position_side} ({', '.join(details)})")

        # ── Entry: 75%+ agreement ────────────────────────────────
        if long_pct >= Decimal(str(self.consensus_threshold)):
            confidence = SignalConfidence.HIGH if long_pct >= Decimal("0.9") else SignalConfidence.MEDIUM
            sl = current_price * (Decimal("1") - self.stop_loss_pct)
            tp = current_price * (Decimal("1") + self.take_profit_pct)
            return self._signal(ctx, TradingDecision.ENTRY_LONG, confidence,
                               f"Bullish consensus ({long_votes}/{enabled}): {', '.join(details)}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"long_votes": Decimal(str(long_votes)),
                                                  "short_votes": Decimal(str(short_votes)),
                                                  "enabled": Decimal(str(enabled))})

        if short_pct >= Decimal(str(self.consensus_threshold)):
            confidence = SignalConfidence.HIGH if short_pct >= Decimal("0.9") else SignalConfidence.MEDIUM
            sl = current_price * (Decimal("1") + self.stop_loss_pct)
            tp = current_price * (Decimal("1") - self.take_profit_pct)
            return self._signal(ctx, TradingDecision.ENTRY_SHORT, confidence,
                               f"Bearish consensus ({short_votes}/{enabled}): {', '.join(details)}",
                               stop_loss=sl, take_profit=tp,
                               indicator_values={"long_votes": Decimal(str(long_votes)),
                                                  "short_votes": Decimal(str(short_votes)),
                                                  "enabled": Decimal(str(enabled))})

        return self._signal(ctx, TradingDecision.HOLD, SignalConfidence.NEUTRAL,
                           f"No consensus (bull={long_votes}/{enabled}, bear={short_votes}/{enabled}): {', '.join(details)}",
                           indicator_values={"long_votes": Decimal(str(long_votes)),
                                              "short_votes": Decimal(str(short_votes)),
                                              "enabled": Decimal(str(enabled))})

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
            strategy="multi_indicator",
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
