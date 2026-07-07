"""Volume Spike strategy.

Detects unusual volume spikes as breakout signal.
LONG: volume > avg_volume * threshold AND close > open.
SHORT: volume > avg_volume * threshold AND close < open.
Exit: next candle closes opposite OR volume returns to normal.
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
DECIMAL_2 = Decimal("2")


@dataclass
class VolumeSpikeStrategy(BaseStrategy):
    """Volume spike breakout detection."""

    volume_sma_period: int = 20
    volume_threshold: Decimal = DECIMAL_2
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="volume_spike",
            version="1.0.0",
            description="Volume Spike Breakout",
            category="momentum",
            min_data_periods=self.volume_sma_period + 2,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.volume_sma_period + 2:
            return self._hold(ctx, "Not enough data")

        current_price = Decimal(str(close_prices[-1]))
        prev_close = Decimal(str(close_prices[-2])) if n >= 2 else current_price

        # Volume data
        volumes = [Decimal(str(c.volume.value)) for c in ctx.ohlcv]
        if len(volumes) < self.volume_sma_period + 1:
            return self._hold(ctx, "Not enough volume data")

        current_volume = volumes[-1]
        prev_volume = volumes[-2] if len(volumes) >= 2 else current_volume

        # Volume SMA
        avg_volume = sum(volumes[-(self.volume_sma_period + 1):-1]) / Decimal(str(self.volume_sma_period))

        # Spike detection
        volume_ratio = current_volume / avg_volume if avg_volume > DECIMAL_ZERO else DECIMAL_ZERO
        is_spike = volume_ratio > self.volume_threshold

        # Candle direction
        last_open = Decimal(str(ctx.ohlcv[-1].open.value))
        last_close = Decimal(str(ctx.ohlcv[-1].close.value))
        bullish = last_close > last_open
        bearish = last_close < last_open

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"
        bars_since_last = n - self._last_signal_bar

        iv = {
            "price": current_price,
            "volume": current_volume,
            "avg_volume": avg_volume,
            "volume_ratio": volume_ratio,
            "prev_volume": prev_volume,
        }

        # Exit: opposite candle or volume normalizes
        if has_long:
            if bearish or volume_ratio < Decimal("1.2"):
                return Signal(
                    strategy="volume_spike",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_LONG,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Exit long: bearish candle or volume normalized ({volume_ratio:.1f}x)",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In volume spike long")

        if has_short:
            if bullish or volume_ratio < Decimal("1.2"):
                return Signal(
                    strategy="volume_spike",
                    strategy_version="1.0.0",
                    exchange=ctx.exchange,
                    symbol=ctx.symbol,
                    timeframe=ctx.timeframe,
                    decision=TradingDecision.EXIT_SHORT,
                    confidence=SignalConfidence.MEDIUM,
                    price=current_price,
                    reason=f"Exit short: bullish candle or volume normalized ({volume_ratio:.1f}x)",
                    indicator_values=iv,
                )
            return self._hold(ctx, "In volume spike short")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry: volume spike + direction
        if is_spike and bullish:
            confidence = SignalConfidence.HIGH if volume_ratio > Decimal("3") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="volume_spike",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Volume spike {volume_ratio:.1f}x avg, bullish candle",
                indicator_values=iv,
            )

        if is_spike and bearish:
            confidence = SignalConfidence.HIGH if volume_ratio > Decimal("3") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="volume_spike",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Volume spike {volume_ratio:.1f}x avg, bearish candle",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No volume spike (ratio {volume_ratio:.1f}x)")

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="volume_spike",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
