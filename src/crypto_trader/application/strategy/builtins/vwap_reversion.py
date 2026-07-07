"""VWAP Reversion strategy.

Mean reversion to VWAP.
LONG: price significantly below VWAP (> 2 std devs) AND RSI oversold.
SHORT: price significantly above VWAP (> 2 std devs) AND RSI overbought.
Exit: price returns to VWAP.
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

DECIMAL_ZERO = Decimal("0")
DECIMAL_30 = Decimal("30")
DECIMAL_70 = Decimal("70")
DECIMAL_2 = Decimal("2")


@dataclass
class VwapReversionStrategy(BaseStrategy):
    """Mean reversion to VWAP with RSI confirmation."""

    rsi_period: int = 14
    rsi_oversold: Decimal = DECIMAL_30
    rsi_overbought: Decimal = DECIMAL_70
    vwap_deviation_mult: Decimal = DECIMAL_2
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="vwap_reversion",
            version="1.0.0",
            description="VWAP Mean Reversion with RSI",
            category="mean_reversion",
            min_data_periods=30,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < 30:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))

        # VWAP from context
        vwap_result = ctx.indicators.get("vwap")
        if not vwap_result or not vwap_result.values:
            return self._hold(ctx, "No VWAP data")

        vwap_val = vwap_result.values[-1]
        if vwap_val <= DECIMAL_ZERO:
            return self._hold(ctx, "VWAP is zero")

        # RSI from context
        rsi_result = ctx.indicators.get("rsi")
        rsi_val: Decimal | None = None
        if rsi_result and rsi_result.values:
            rsi_val = rsi_result.values[-1]

        # Calculate price deviation from VWAP (as %)
        deviation_pct = (current_price - vwap_val) / vwap_val

        # Standard deviation of price from VWAP over lookback
        from crypto_trader.application.indicators.builtins.math import stddev
        lookback = min(30, len(close_prices))
        deviations = [(Decimal(str(p)) - vwap_val) / vwap_val for p in close_prices[-lookback:]]
        price_std = stddev(deviations) if len(deviations) > 1 else Decimal("0.01")

        # How many std devs away
        std_devs_away = deviation_pct / price_std if price_std > DECIMAL_ZERO else DECIMAL_ZERO
        far_below = std_devs_away < -self.vwap_deviation_mult
        far_above = std_devs_away > self.vwap_deviation_mult

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "vwap": vwap_val,
            "rsi": rsi_val or DECIMAL_ZERO,
            "deviation_pct": deviation_pct * Decimal("100"),
            "std_devs": std_devs_away,
        }

        # Exit: price returns to VWAP
        if has_long:
            if current_price >= vwap_val:
                return Signal(
                    strategy="vwap_reversion",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Price {current_price:.2f} returned to VWAP {vwap_val:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In VWAP reversion long")

        if has_short:
            if current_price <= vwap_val:
                return Signal(
                    strategy="vwap_reversion",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Price {current_price:.2f} returned to VWAP {vwap_val:.2f}",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In VWAP reversion short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: far from VWAP + RSI extreme
        if far_below and rsi_val is not None and rsi_val < self.rsi_oversold:
            confidence = SignalConfidence.HIGH if std_devs_away < -Decimal("3") or (rsi_val is not None and rsi_val < Decimal("25")) else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="vwap_reversion",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Price {std_devs_away:.1f} std devs below VWAP, RSI {rsi_val:.1f} oversold",
                indicator_values=iv,
            )

        if far_above and rsi_val is not None and rsi_val > self.rsi_overbought:
            confidence = SignalConfidence.HIGH if std_devs_away > Decimal("3") or (rsi_val is not None and rsi_val > Decimal("75")) else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="vwap_reversion",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Price {std_devs_away:.1f} std devs above VWAP, RSI {rsi_val:.1f} overbought",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No signal (dev {std_devs_away:.1f} std, RSI {rsi_val})")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="vwap_reversion",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
