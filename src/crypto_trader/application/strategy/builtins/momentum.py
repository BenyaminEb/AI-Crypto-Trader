"""Momentum strategy using Rate of Change (ROC).

LONG: ROC > threshold AND volume increasing.
SHORT: ROC < -threshold AND volume increasing.
Exit: ROC crosses 0.
Uses raw price data, no indicator dependencies.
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


@dataclass
class MomentumStrategy(BaseStrategy):
    """Rate of Change momentum strategy."""

    roc_period: int = 14
    roc_threshold_pct: Decimal = Decimal("2")  # 2%
    volume_sma_period: int = 20
    volume_increase_factor: Decimal = Decimal("1.2")
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="momentum",
            version="1.0.0",
            description="Rate of Change Momentum",
            category="momentum",
            min_data_periods=self.roc_period + 2,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.roc_period + 2:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))
        prev_price = Decimal(str(close_prices[-(self.roc_period + 1)]))

        # ROC = ((current - prev) / prev) * 100
        roc = ((current_price - prev_price) / prev_price) * Decimal("100")

        # Volume check
        volumes = [c.volume.value for c in ctx.ohlcv]
        if len(volumes) >= self.volume_sma_period + 1:
            recent_volumes = [Decimal(str(v)) for v in volumes]
            avg_volume = sum(recent_volumes[-(self.volume_sma_period + 1):-1]) / Decimal(str(self.volume_sma_period))
            current_volume = recent_volumes[-1]
            volume_increasing = current_volume > avg_volume * self.volume_increase_factor
        else:
            avg_volume = DECIMAL_ZERO
            current_volume = DECIMAL_ZERO
            volume_increasing = False

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        # Previous ROC for crossover detection
        prev_roc: Decimal | None = None
        if n >= self.roc_period + 2:
            p_close = Decimal(str(close_prices[-(self.roc_period + 2)]))
            p_prev = Decimal(str(close_prices[-(self.roc_period * 2 + 1)])) if n >= self.roc_period * 2 + 2 else DECIMAL_ZERO
            if p_prev > DECIMAL_ZERO:
                prev_roc = ((p_close - p_prev) / p_prev) * Decimal("100")

        iv = {
            "roc": roc,
            "price": current_price,
            "volume": current_volume,
            "avg_volume": avg_volume,
        }

        # Exit: ROC crosses 0
        if has_long:
            if prev_roc is not None and prev_roc > DECIMAL_ZERO and roc <= DECIMAL_ZERO:
                return Signal(
                    strategy="momentum",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"ROC {roc:.2f}% crossed below 0",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In momentum long")

        if has_short:
            if prev_roc is not None and prev_roc < DECIMAL_ZERO and roc >= DECIMAL_ZERO:
                return Signal(
                    strategy="momentum",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"ROC {roc:.2f}% crossed above 0",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In momentum short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: ROC above/below threshold + volume confirmation
        if roc > self.roc_threshold_pct and volume_increasing:
            confidence = SignalConfidence.HIGH if roc > self.roc_threshold_pct * Decimal("2") and volume_increasing else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="momentum",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"ROC {roc:.2f}% > {self.roc_threshold_pct}%, volume {current_volume/avg_volume:.1f}x avg",
                indicator_values=iv,
            )

        if roc < -self.roc_threshold_pct and volume_increasing:
            confidence = SignalConfidence.HIGH if roc < -self.roc_threshold_pct * Decimal("2") and volume_increasing else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="momentum",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"ROC {roc:.2f}% < {-self.roc_threshold_pct}%, volume {current_volume/avg_volume:.1f}x avg",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No momentum (ROC {roc:.2f}%)")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="momentum",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
