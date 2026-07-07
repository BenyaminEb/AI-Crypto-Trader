"""Volatility Expansion strategy.

Detects volatility expansion via ATR increase.
LONG: ATR > ATR_SMA * 1.5 AND price above EMA_20 AND RSI > 50.
SHORT: ATR > ATR_SMA * 1.5 AND price below EMA_20 AND RSI < 50.
Exit: ATR contracts back below threshold.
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
DECIMAL_50 = Decimal("50")
DECIMAL_1_5 = Decimal("1.5")


@dataclass
class VolatilityExpansionStrategy(BaseStrategy):
    """ATR volatility expansion with trend confirmation."""

    atr_period: int = 14
    atr_sma_period: int = 20
    ema_period: int = 20
    rsi_period: int = 14
    expansion_multiplier: Decimal = DECIMAL_1_5
    contract_multiplier: Decimal = Decimal("1.1")
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="volatility_expansion",
            version="1.0.0",
            description="ATR Volatility Expansion",
            category="volatility",
            min_data_periods=max(self.atr_period, self.atr_sma_period, self.ema_period) + 5,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < max(self.atr_period, self.atr_sma_period, self.ema_period) + 5:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))

        # ATR from context
        atr_result = ctx.indicators.get("atr")
        if not atr_result or not atr_result.values or len(atr_result.values) < self.atr_sma_period + 1:
            return self._hold(ctx, "No valid ATR data")

        atr_val = atr_result.values[-1]
        atr_series = list(atr_result.values)

        # ATR SMA (simple average of ATR values)
        atr_sma = sum(atr_series[-self.atr_sma_period:]) / Decimal(str(self.atr_sma_period))

        # Expansion check
        is_expanding = atr_val > atr_sma * self.expansion_multiplier
        is_contracting = atr_val < atr_sma * self.contract_multiplier

        # EMA from context or calculate
        ema_result = ctx.indicators.get("ema")
        ema_20: Decimal | None = None
        if ema_result and ema_result.values:
            ema_20 = ema_result.current_value
        else:
            from crypto_trader.application.indicators.builtins.math import emma
            ema_series = list(emma(close_prices, self.ema_period))
            if ema_series:
                ema_20 = ema_series[-1]

        if ema_20 is None:
            return self._hold(ctx, "No EMA data")

        # RSI from context
        rsi_result = ctx.indicators.get("rsi")
        rsi_val: Decimal | None = None
        if rsi_result and rsi_result.values:
            rsi_val = rsi_result.values[-1]

        price_above_ema = current_price > ema_20
        price_below_ema = current_price < ema_20
        rsi_above_50 = rsi_val is not None and rsi_val > DECIMAL_50
        rsi_below_50 = rsi_val is not None and rsi_val < DECIMAL_50

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "atr": atr_val,
            "atr_sma": atr_sma,
            "ema_20": ema_20,
            "rsi": rsi_val or DECIMAL_ZERO,
            "expansion_ratio": atr_val / atr_sma if atr_sma > DECIMAL_ZERO else DECIMAL_ZERO,
        }

        # Exit: ATR contracts
        if has_long:
            if is_contracting:
                return Signal(
                    strategy="volatility_expansion",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"ATR {atr_val:.2f} contracted to {atr_val/atr_sma:.2f}x SMA",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In volatility long")

        if has_short:
            if is_contracting:
                return Signal(
                    strategy="volatility_expansion",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"ATR {atr_val:.2f} contracted to {atr_val/atr_sma:.2f}x SMA",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In volatility short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: volatility expansion + trend + momentum
        if is_expanding and price_above_ema and rsi_above_50:
            confidence = SignalConfidence.HIGH if atr_val > atr_sma * Decimal("2") and rsi_val is not None and rsi_val > Decimal("60") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="volatility_expansion",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Vol expansion: ATR {atr_val:.2f} is {atr_val/atr_sma:.1f}x SMA, price above EMA_20, RSI {rsi_val:.1f}",
                indicator_values=iv,
            )

        if is_expanding and price_below_ema and rsi_below_50:
            confidence = SignalConfidence.HIGH if atr_val > atr_sma * Decimal("2") and rsi_val is not None and rsi_val < Decimal("40") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="volatility_expansion",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Vol expansion: ATR {atr_val:.2f} is {atr_val/atr_sma:.1f}x SMA, price below EMA_20, RSI {rsi_val:.1f}",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No vol expansion (ratio {atr_val/atr_sma:.2f}x)")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="volatility_expansion",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
