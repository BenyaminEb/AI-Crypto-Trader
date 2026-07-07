"""EMA + MACD strategy.

LONG: price > EMA_50 AND MACD > signal AND MACD > 0.
SHORT: price < EMA_50 AND MACD < signal AND MACD < 0.
Exit: MACD crosses opposite side.
Higher timeframe filter via EMA_200.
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

DECIMAL_ZERO = Decimal("0")


@dataclass
class EmaMacdStrategy(BaseStrategy):
    """EMA trend filter + MACD momentum confirmation."""

    ema_period: int = 50
    ema_200_period: int = 200
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    cooldown_bars: int = 5

    _last_signal_bar: int = -100

    @property
    def meta(self) -> StrategyMeta:
        return StrategyMeta(
            name="ema_macd",
            version="1.0.0",
            description="EMA Trend Filter with MACD Confirmation",
            category="trend_following",
            min_data_periods=max(self.ema_period, self.ema_200_period, self.macd_slow + self.macd_signal),
            multi_timeframe=True,
        )

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        close_prices = list(ctx.close_prices)
        n = len(close_prices)

        if n < self.macd_slow + self.macd_signal:
            return self._hold(ctx, "Not enough data")

        # EMA from context
        ema_result = ctx.indicators.get("ema")
        ema_50: Decimal | None = None
        ema_200: Decimal | None = None

        if ema_result and ema_result.values:
            # Indicator returns single series; we need right period
            ema_50 = ema_result.current_value

        # Calculate EMA_200 manually if not in context
        from crypto_trader.application.indicators.builtins.math import emma
        if len(close_prices) >= self.ema_200_period:
            ema_200_series = list(emma(close_prices, self.ema_200_period))
            if ema_200_series:
                ema_200 = ema_200_series[-1]

        # MACD from context
        macd_result = ctx.indicators.get("macd")
        macd_line: Decimal | None = None
        macd_signal_line: Decimal | None = None

        if macd_result and macd_result.values:
            macd_line = macd_result.values[-1]
            signal_extra = macd_result.extra.get("signal")
            if signal_extra:
                macd_signal_line = signal_extra[-1]

        current_price = Decimal(str(close_prices[-1]))
        price_above_ema_50 = ema_50 is not None and current_price > ema_50
        price_below_ema_50 = ema_50 is not None and current_price < ema_50

        # Higher timeframe filter: EMA_200
        trend_bullish = ema_200 is not None and current_price > ema_200
        trend_bearish = ema_200 is not None and current_price < ema_200

        has_long = ctx.current_position_side == "LONG"
        has_short = ctx.current_position_side == "SHORT"

        bars_since_last = n - self._last_signal_bar

        # Exit logic
        if has_long and macd_line is not None and macd_signal_line is not None:
            if crossunder([macd_line], [macd_signal_line]):
                return self._exit_long(ctx, ema_50, macd_line, macd_signal_line)
            return self._hold(ctx, "In long position")

        if has_short and macd_line is not None and macd_signal_line is not None:
            if crossover([macd_line], [macd_signal_line]):
                return self._exit_short(ctx, ema_50, macd_line, macd_signal_line)
            return self._hold(ctx, "In short position")

        if bars_since_last < self.cooldown_bars:
            return self._hold(ctx, f"Cooldown {bars_since_last}/{self.cooldown_bars}")

        # Entry logic
        iv = {
            "price": current_price,
            "ema_50": ema_50 or DECIMAL_ZERO,
            "ema_200": ema_200 or DECIMAL_ZERO,
            "macd": macd_line or DECIMAL_ZERO,
            "macd_signal": macd_signal_line or DECIMAL_ZERO,
        }

        if (
            price_above_ema_50
            and macd_line is not None
            and macd_signal_line is not None
            and macd_line > macd_signal_line
            and macd_line > DECIMAL_ZERO
            and trend_bullish
        ):
            confidence = SignalConfidence.HIGH if macd_line > macd_signal_line * Decimal("1.1") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="ema_macd",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_LONG,
                confidence=confidence,
                price=current_price,
                reason=f"Bullish: price above EMA_50, MACD {macd_line:.2f} > signal {macd_signal_line:.2f}, MACD > 0",
                indicator_values=iv,
            )

        if (
            price_below_ema_50
            and macd_line is not None
            and macd_signal_line is not None
            and macd_line < macd_signal_line
            and macd_line < DECIMAL_ZERO
            and trend_bearish
        ):
            confidence = SignalConfidence.HIGH if macd_line < macd_signal_line * Decimal("0.9") else SignalConfidence.MEDIUM
            self._last_signal_bar = n
            return Signal(
                strategy="ema_macd",
                strategy_version="1.0.0",
                exchange=ctx.exchange,
                symbol=ctx.symbol,
                timeframe=ctx.timeframe,
                decision=TradingDecision.ENTRY_SHORT,
                confidence=confidence,
                price=current_price,
                reason=f"Bearish: price below EMA_50, MACD {macd_line:.2f} < signal {macd_signal_line:.2f}, MACD < 0",
                indicator_values=iv,
            )

        return self._hold(ctx, f"No signal (price/ema_50/macd alignment not met)")

    def _exit_long(self, ctx: StrategyContext, ema: Decimal | None, macd: Decimal, signal: Decimal) -> Signal:
        return Signal(
            strategy="ema_macd",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.EXIT_LONG,
            confidence=SignalConfidence.MEDIUM,
            reason=f"Exit long: MACD {macd:.2f} crossed below signal {signal:.2f}",
            indicator_values={"macd": macd, "macd_signal": signal},
        )

    def _exit_short(self, ctx: StrategyContext, ema: Decimal | None, macd: Decimal, signal: Decimal) -> Signal:
        return Signal(
            strategy="ema_macd",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.EXIT_SHORT,
            confidence=SignalConfidence.MEDIUM,
            reason=f"Exit short: MACD {macd:.2f} crossed above signal {signal:.2f}",
            indicator_values={"macd": macd, "macd_signal": signal},
        )

    def _hold(self, ctx: StrategyContext, reason: str) -> Signal:
        return Signal(
            strategy="ema_macd",
            strategy_version="1.0.0",
            exchange=ctx.exchange,
            symbol=ctx.symbol,
            timeframe=ctx.timeframe,
            decision=TradingDecision.HOLD,
            reason=reason,
        )
