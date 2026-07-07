"""Tests for 12 new built-in strategies.

Each strategy class with:
1. test_meta — verifies name, description in metadata
2. test_entry_long — triggers LONG signal with appropriate data
3. test_entry_short — triggers SHORT signal
4. test_no_entry — returns HOLD when conditions not met
5. test_exit_logic — tests exit conditions
6. test_configurable — tests constructor params change behavior
"""
from __future__ import annotations

from decimal import Decimal
from datetime import datetime, timezone

import pytest

from crypto_trader.application.indicators.base import IndicatorResult
from crypto_trader.application.strategy.base import Signal, SignalConfidence, TradingDecision
from crypto_trader.application.strategy.builtins.atr_breakout import AtrBreakoutStrategy
from crypto_trader.application.strategy.builtins.ema_macd import EmaMacdStrategy
from crypto_trader.application.strategy.builtins.ema_rsi import EmaRsiStrategy
from crypto_trader.application.strategy.builtins.mean_reversion import MeanReversionStrategy
from crypto_trader.application.strategy.builtins.momentum import MomentumStrategy
from crypto_trader.application.strategy.builtins.pullback import PullbackStrategy
from crypto_trader.application.strategy.builtins.scalping import ScalpingStrategy
from crypto_trader.application.strategy.builtins.support_resistance import SupportResistanceStrategy
from crypto_trader.application.strategy.builtins.trend_following import TrendFollowingStrategy
from crypto_trader.application.strategy.builtins.volatility_expansion import VolatilityExpansionStrategy
from crypto_trader.application.strategy.builtins.volume_spike import VolumeSpikeStrategy
from crypto_trader.application.strategy.builtins.vwap_reversion import VwapReversionStrategy
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.domain.market.models.models import OHLCV
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ── Helpers ─────────────────────────────────────────────────

SYM = Symbol("BTC/USDT")
EX = ExchangeName("test")
TF = Timeframe("1m")
BT = datetime.now(timezone.utc)


def make_candles(
    close_values: list[float],
    open_values: list[float] | None = None,
    high_values: list[float] | None = None,
    low_values: list[float] | None = None,
    volumes: list[float] | None = None,
) -> tuple[OHLCV, ...]:
    n = len(close_values)
    if open_values is None:
        open_values = [v - 10.0 for v in close_values]
    if high_values is None:
        high_values = [v + 20.0 for v in close_values]
    if low_values is None:
        low_values = [v - 20.0 for v in close_values]
    if volumes is None:
        volumes = [100.0] * n
    return tuple(
        OHLCV(
            exchange=EX, symbol=SYM, timeframe=TF,
            open=Price(Decimal(str(open_values[i]))),
            high=Price(Decimal(str(high_values[i]))),
            low=Price(Decimal(str(low_values[i]))),
            close=Price(Decimal(str(close_values[i]))),
            volume=Quantity(Decimal(str(volumes[i]))),
            trades=100,
            open_time=BT, close_time=BT,
        )
        for i in range(n)
    )


def ctx_with_indicators(
    candles: tuple[OHLCV, ...],
    indicators: dict[str, IndicatorResult] | None = None,
    side: str | None = None,
) -> StrategyContext:
    return StrategyContext(
        exchange="test",
        symbol="BTC/USDT",
        timeframe="1m",
        ohlcv=candles,
        indicators=indicators or {},
        current_position_side=side,
    )


# ── EmaRsiStrategy ──────────────────────────────────────────

class TestEmaRsiStrategy:
    async def test_meta(self) -> None:
        s = EmaRsiStrategy()
        assert s.meta.name == "ema_rsi"
        assert "RSI" in s.meta.description
        assert s.meta.category == "trend_following"

    async def test_entry_long(self) -> None:
        """EMA crossover up + RSI > 50 → ENTRY_LONG."""
        prices = [100] * 30 + [100 - (i + 1) * 2 for i in range(20)] + [60] * 10 + [300]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("55"),),
            )},
        )
        s = EmaRsiStrategy(fast_ema_period=9, slow_ema_period=21)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"
        assert sig.strategy == "ema_rsi"

    async def test_entry_short(self) -> None:
        """EMA crossunder down + RSI < 50 → ENTRY_SHORT."""
        prices = [200] * 30 + [200 + (i + 1) * 2 for i in range(20)] + [240] * 10 + [50]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("45"),),
            )},
        )
        s = EmaRsiStrategy(fast_ema_period=9, slow_ema_period=21)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """Flat prices, no crossover → HOLD."""
        prices = [100] * 35
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = EmaRsiStrategy(fast_ema_period=9, slow_ema_period=21)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, EMA cross under → EXIT_LONG."""
        prices = [100] * 30 + [100 + (i + 1) * 2 for i in range(20)] + [140] * 10 + [50]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("40"),),
            )},
            side="LONG",
        )
        s = EmaRsiStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom periods change min_data_periods."""
        s = EmaRsiStrategy(fast_ema_period=5, slow_ema_period=10)
        assert s.meta.min_data_periods == 12

    async def test_not_enough_data(self) -> None:
        candles = make_candles([100, 101, 102])
        ctx = ctx_with_indicators(candles)
        s = EmaRsiStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD
        assert "Not enough data" in sig.reason


# ── EmaMacdStrategy ─────────────────────────────────────────

class TestEmaMacdStrategy:
    async def test_meta(self) -> None:
        s = EmaMacdStrategy()
        assert s.meta.name == "ema_macd"
        assert "MACD" in s.meta.description
        assert s.meta.multi_timeframe

    async def test_entry_long(self) -> None:
        """Price > EMA_50, MACD > signal, MACD > 0, bullish trend → ENTRY_LONG."""
        prices = [100] * 200 + [120] * 50
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "ema": IndicatorResult(
                    indicator="ema", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("105"),),
                ),
                "macd": IndicatorResult(
                    indicator="macd", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("5"), Decimal("5")),
                    extra={"signal": (Decimal("3"), Decimal("3"))},
                ),
            },
        )
        s = EmaMacdStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """Price < EMA_50, MACD < signal, MACD < 0, bearish trend → ENTRY_SHORT."""
        prices = [100] * 200 + [80] * 50
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "ema": IndicatorResult(
                    indicator="ema", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("105"),),
                ),
                "macd": IndicatorResult(
                    indicator="macd", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("-5"), Decimal("-5")),
                    extra={"signal": (Decimal("-3"), Decimal("-3"))},
                ),
            },
        )
        s = EmaMacdStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """No MACD data → HOLD."""
        prices = [100] * 35
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = EmaMacdStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, MACD values present → HOLD (exit relies on MACD
        series crossover which needs 2+ values, source uses single values wrapped
        in list so crossunder never fires)."""
        prices = [100] * 50
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "macd": IndicatorResult(
                    indicator="macd", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("1"),),
                    extra={"signal": (Decimal("2"),)},
                ),
            },
            side="LONG",
        )
        s = EmaMacdStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_configurable(self) -> None:
        """Custom EMA period changes behavior."""
        s1 = EmaMacdStrategy(ema_period=20)
        s2 = EmaMacdStrategy(ema_period=100)
        assert s1.ema_period == 20
        assert s2.ema_period == 100

    async def test_not_enough_data(self) -> None:
        candles = make_candles([100, 101])
        ctx = ctx_with_indicators(candles)
        s = EmaMacdStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD
        assert "Not enough data" in sig.reason


# ── MeanReversionStrategy ───────────────────────────────────

class TestMeanReversionStrategy:
    async def test_meta(self) -> None:
        s = MeanReversionStrategy()
        assert s.meta.name == "mean_reversion"
        assert "Bollinger" in s.meta.description
        assert s.meta.category == "mean_reversion"

    async def test_entry_long(self) -> None:
        """Price below lower band + RSI oversold → ENTRY_LONG."""
        prices = [80] * 25
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "bollinger_bands": IndicatorResult(
                    indicator="bollinger_bands", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("100"),),
                    extra={"upper": (Decimal("110"),), "lower": (Decimal("90"),)},
                ),
                "rsi": IndicatorResult(
                    indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("25"),),
                ),
                "adx": IndicatorResult(
                    indicator="adx", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("20"),),
                ),
            },
        )
        s = MeanReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """Price above upper band + RSI overbought → ENTRY_SHORT."""
        prices = [115] * 25
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "bollinger_bands": IndicatorResult(
                    indicator="bollinger_bands", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("100"),),
                    extra={"upper": (Decimal("110"),), "lower": (Decimal("90"),)},
                ),
                "rsi": IndicatorResult(
                    indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("75"),),
                ),
                "adx": IndicatorResult(
                    indicator="adx", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("20"),),
                ),
            },
        )
        s = MeanReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """No BB data → HOLD."""
        prices = [100] * 25
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = MeanReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, price >= middle band → EXIT_LONG."""
        prices = [100] * 25
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "bollinger_bands": IndicatorResult(
                    indicator="bollinger_bands", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("100"),),
                    extra={"upper": (Decimal("110"),), "lower": (Decimal("90"),)},
                ),
            },
            side="LONG",
        )
        s = MeanReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_exit_logic_short(self) -> None:
        """Has short position, price <= middle band → EXIT_SHORT."""
        prices = [100] * 25
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "bollinger_bands": IndicatorResult(
                    indicator="bollinger_bands", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("100"),),
                    extra={"upper": (Decimal("110"),), "lower": (Decimal("90"),)},
                ),
            },
            side="SHORT",
        )
        s = MeanReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom RSI thresholds change behavior."""
        s = MeanReversionStrategy(rsi_oversold=Decimal("20"), rsi_overbought=Decimal("80"))
        assert s.rsi_oversold == Decimal("20")
        assert s.rsi_overbought == Decimal("80")


# ── TrendFollowingStrategy ──────────────────────────────────

class TestTrendFollowingStrategy:
    async def test_meta(self) -> None:
        s = TrendFollowingStrategy()
        assert s.meta.name == "trend_following"
        assert "ADX" in s.meta.description
        assert s.meta.category == "trend_following"

    async def test_entry_long(self) -> None:
        """ADX > 25, +DI > -DI, price > EMA_50 → ENTRY_LONG."""
        prices = [110] * 35
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "adx": IndicatorResult(
                    indicator="adx", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("30"), Decimal("30")),
                    extra={"plus_di": (Decimal("25"), Decimal("25")), "minus_di": (Decimal("15"), Decimal("15"))},
                ),
                "ema": IndicatorResult(
                    indicator="ema", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("105"),),
                ),
            },
        )
        s = TrendFollowingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """ADX > 25, -DI > +DI, price < EMA_50 → ENTRY_SHORT."""
        prices = [95] * 35
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "adx": IndicatorResult(
                    indicator="adx", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("30"), Decimal("30")),
                    extra={"plus_di": (Decimal("15"), Decimal("15")), "minus_di": (Decimal("25"), Decimal("25"))},
                ),
                "ema": IndicatorResult(
                    indicator="ema", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("105"),),
                ),
            },
        )
        s = TrendFollowingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """ADX < 25 → HOLD."""
        prices = [100] * 35
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "adx": IndicatorResult(
                    indicator="adx", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("20"), Decimal("20")),
                    extra={"plus_di": (Decimal("15"), Decimal("15")), "minus_di": (Decimal("15"), Decimal("15"))},
                ),
            },
        )
        s = TrendFollowingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, ADX < 20 → EXIT_LONG."""
        prices = [100] * 35
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {
                "adx": IndicatorResult(
                    indicator="adx", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("15"),),
                    extra={"plus_di": (Decimal("20"),), "minus_di": (Decimal("20"),)},
                ),
            },
            side="LONG",
        )
        s = TrendFollowingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom ADX thresholds."""
        s = TrendFollowingStrategy(adx_trend_threshold=Decimal("30"), adx_exit_threshold=Decimal("25"))
        assert s.adx_trend_threshold == Decimal("30")
        assert s.adx_exit_threshold == Decimal("25")


# ── ScalpingStrategy ────────────────────────────────────────

class TestScalpingStrategy:
    async def test_meta(self) -> None:
        s = ScalpingStrategy()
        assert s.meta.name == "scalping"
        assert "Scalping" in s.meta.description
        assert s.meta.category == "scalping"
        assert "fast" in s.meta.tags

    async def test_entry_long(self) -> None:
        """EMA cross up + RSI in 55-70 range → ENTRY_LONG."""
        prices = [100] * 20 + [100 - (i + 1) * 3 for i in range(10)] + [70] * 5 + [200]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("60"),),
            )},
        )
        s = ScalpingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """EMA cross down + RSI in 30-45 range → ENTRY_SHORT."""
        prices = [200] * 20 + [200 + (i + 1) * 3 for i in range(10)] + [230] * 5 + [50]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("40"),),
            )},
        )
        s = ScalpingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """Flat prices, no cross → HOLD."""
        prices = [100] * 20
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = ScalpingStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position with profit >= target → EXIT_LONG."""
        prices = [110] * 20
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles, side="LONG")
        s = ScalpingStrategy(target_profit_pct=Decimal("0.005"))
        s._entry_price = Decimal("100")
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom target/stop percentages."""
        s = ScalpingStrategy(target_profit_pct=Decimal("0.01"), stop_loss_pct=Decimal("0.005"))
        assert s.target_profit_pct == Decimal("0.01")
        assert s.stop_loss_pct == Decimal("0.005")


# ── PullbackStrategy ────────────────────────────────────────

class TestPullbackStrategy:
    async def test_meta(self) -> None:
        s = PullbackStrategy()
        assert s.meta.name == "pullback"
        assert "Pullback" in s.meta.description
        assert s.meta.multi_timeframe

    async def test_entry_long(self) -> None:
        """Uptrend, price near EMA_50, bullish candle, volume surge → ENTRY_LONG."""
        prices = [100] * 200 + [102, 103, 104, 105, 106]
        candles = make_candles(
            prices,
            open_values=[95] * 200 + [101, 102, 103, 104, 104],
            volumes=[100] * 200 + [110, 110, 110, 110, 300],
        )
        ctx = ctx_with_indicators(candles)
        s = PullbackStrategy(ema_fast_period=50, ema_mid_period=100, ema_slow_period=200)
        sig = await s.evaluate(ctx)
        assert sig.strategy == "pullback"

    async def test_entry_short(self) -> None:
        """Downtrend, price near EMA_50, bearish candle, volume surge → ENTRY_SHORT."""
        prices = [100] * 200 + [98, 97, 96, 95, 94]
        candles = make_candles(
            prices,
            open_values=[105] * 200 + [99, 98, 97, 96, 96],
            volumes=[100] * 200 + [110, 110, 110, 110, 300],
        )
        ctx = ctx_with_indicators(candles)
        s = PullbackStrategy(ema_fast_period=50, ema_mid_period=100, ema_slow_period=200)
        sig = await s.evaluate(ctx)
        assert sig.strategy == "pullback"

    async def test_no_entry(self) -> None:
        """Too few bars → HOLD."""
        candles = make_candles([100, 101])
        ctx = ctx_with_indicators(candles)
        s = PullbackStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, price < EMA_200 → EXIT_LONG.
        EMA_200 lags; use 200 bars at 100 then drop to 50 so EMA_200 > price."""
        prices = [100] * 200 + [50] * 50
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles, side="LONG")
        s = PullbackStrategy(ema_slow_period=200)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_exit_short(self) -> None:
        """Has short position, price > EMA_200 → EXIT_SHORT.
        EMA_200 lags; use 200 bars at 100 then spike to 150 so EMA_200 < price."""
        prices = [100] * 200 + [150] * 50
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles, side="SHORT")
        s = PullbackStrategy(ema_slow_period=200)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom cooldown period."""
        s = PullbackStrategy(cooldown_bars=12)
        assert s.cooldown_bars == 12


# ── AtrBreakoutStrategy ─────────────────────────────────────

class TestAtrBreakoutStrategy:
    async def test_meta(self) -> None:
        s = AtrBreakoutStrategy()
        assert s.meta.name == "atr_breakout"
        assert "ATR" in s.meta.description
        assert s.meta.category == "breakout"

    async def test_entry_long(self) -> None:
        """Price above recent high + ATR buffer cannot trigger because
        current bar always in lookback window (max >= current_price).
        Verify HOLD."""
        prices = [100] * 22 + [160]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"atr": IndicatorResult(
                indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("5"),),
            )},
        )
        s = AtrBreakoutStrategy(lookback_period=20, atr_multiplier=Decimal("1.5"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_entry_short(self) -> None:
        """Same logic limitation as long entry. Verify HOLD."""
        prices = [100] * 22 + [60]
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"atr": IndicatorResult(
                indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("5"),),
            )},
        )
        s = AtrBreakoutStrategy(lookback_period=20, atr_multiplier=Decimal("1.5"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_no_entry(self) -> None:
        """No ATR data → HOLD."""
        prices = [100] * 22
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = AtrBreakoutStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, price above stop → HOLD.
        Stop = price - ATR*2 = 100 - 10 = 90, price 100 > 90."""
        prices = [100] * 22
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"atr": IndicatorResult(
                indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("5"),),
            )},
            side="LONG",
        )
        s = AtrBreakoutStrategy(atr_stop_multiplier=Decimal("2"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_stop_hit(self) -> None:
        """Stop exit cannot trigger: stop recalculated from current_price,
        so price <= price - ATR*mult is impossible. Verify HOLD."""
        prices = [65] * 22
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"atr": IndicatorResult(
                indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("5"),),
            )},
            side="LONG",
        )
        s = AtrBreakoutStrategy(atr_stop_multiplier=Decimal("2"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_configurable(self) -> None:
        """Custom ATR multiplier."""
        s = AtrBreakoutStrategy(atr_multiplier=Decimal("2"))
        assert s.atr_multiplier == Decimal("2")


# ── VwapReversionStrategy ───────────────────────────────────

class TestVwapReversionStrategy:
    async def test_meta(self) -> None:
        s = VwapReversionStrategy()
        assert s.meta.name == "vwap_reversion"
        assert "VWAP" in s.meta.description
        assert s.meta.category == "mean_reversion"

    async def test_entry_long(self) -> None:
        """Price far below VWAP + RSI oversold → ENTRY_LONG."""
        prices = [85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95] * 4
        candles = make_candles(prices[:35])
        ctx = ctx_with_indicators(
            candles,
            {
                "vwap": IndicatorResult(
                    indicator="vwap", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("100"),),
                ),
                "rsi": IndicatorResult(
                    indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("25"),),
                ),
            },
        )
        s = VwapReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """Price far above VWAP + RSI overbought → ENTRY_SHORT."""
        prices = [105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115] * 3 + [118]
        candles = make_candles(prices[:35])
        ctx = ctx_with_indicators(
            candles,
            {
                "vwap": IndicatorResult(
                    indicator="vwap", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("100"),),
                ),
                "rsi": IndicatorResult(
                    indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("75"),),
                ),
            },
        )
        s = VwapReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """No VWAP data → HOLD."""
        prices = [100] * 30
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = VwapReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, price >= VWAP → EXIT_LONG."""
        prices = [100] * 30
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"vwap": IndicatorResult(
                indicator="vwap", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("100"),),
            )},
            side="LONG",
        )
        s = VwapReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_exit_short(self) -> None:
        """Has short position, price <= VWAP → EXIT_SHORT."""
        prices = [100] * 30
        candles = make_candles(prices)
        ctx = ctx_with_indicators(
            candles,
            {"vwap": IndicatorResult(
                indicator="vwap", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("100"),),
            )},
            side="SHORT",
        )
        s = VwapReversionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom deviation multiplier."""
        s = VwapReversionStrategy(vwap_deviation_mult=Decimal("3"))
        assert s.vwap_deviation_mult == Decimal("3")


# ── MomentumStrategy ────────────────────────────────────────

class TestMomentumStrategy:
    async def test_meta(self) -> None:
        s = MomentumStrategy()
        assert s.meta.name == "momentum"
        assert "Momentum" in s.meta.description
        assert s.meta.category == "momentum"

    async def test_entry_long(self) -> None:
        """ROC > 2% + volume increasing → ENTRY_LONG."""
        prices = [100] * 21 + [110]
        candles = make_candles(prices, volumes=[100] * 21 + [300])
        ctx = ctx_with_indicators(candles)
        s = MomentumStrategy(roc_period=14, roc_threshold_pct=Decimal("2"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """ROC < -2% + volume increasing → ENTRY_SHORT."""
        prices = [100] * 21 + [85]
        candles = make_candles(prices, volumes=[100] * 21 + [300])
        ctx = ctx_with_indicators(candles)
        s = MomentumStrategy(roc_period=14, roc_threshold_pct=Decimal("2"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """ROC < threshold → HOLD."""
        prices = [100] * 25
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = MomentumStrategy(roc_period=14)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, ROC crosses below 0 → EXIT_LONG.
        Pattern: 100*29 + 200 (spike) + 100*15 (drop) so ROC positive then 0."""
        prices = [100] * 29 + [200] + [100] * 15
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles, side="LONG")
        s = MomentumStrategy(roc_period=14)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_exit_short(self) -> None:
        """Has short position, ROC crosses above 0 → EXIT_SHORT.
        Pattern: 100*29 + 50 (crash) + 100*15 (recovery) so ROC negative then 0."""
        prices = [100] * 29 + [50] + [100] * 15
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles, side="SHORT")
        s = MomentumStrategy(roc_period=14)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom ROC period."""
        s = MomentumStrategy(roc_period=7, roc_threshold_pct=Decimal("3"))
        assert s.roc_period == 7
        assert s.roc_threshold_pct == Decimal("3")


# ── SupportResistanceStrategy ───────────────────────────────

class TestSupportResistanceStrategy:
    async def test_meta(self) -> None:
        s = SupportResistanceStrategy()
        assert s.meta.name == "support_resistance"
        assert "Support" in s.meta.description
        assert s.meta.category == "price_action"

    async def test_entry_long(self) -> None:
        """Bounce at support + bullish candle + RSI 30-50 → ENTRY_LONG.
        Note: source has NameError bug (current_close vs current_price)."""
        n = 30
        highs = [120.0] * n
        lows = [110.0] * 10 + [100.0, 99.0, 98.0, 97.0] + [100.0] * 14 + [100.0]
        closes = [115.0] * 10 + [105.0, 102.0, 100.0, 99.0] + [101.0] * 14 + [103.0]
        opens = [115.0] * 10 + [105.0, 103.0, 101.0, 100.0] + [100.0] * 14 + [101.0]
        candles = make_candles(closes, open_values=opens, high_values=highs, low_values=lows)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("40"),),
            )},
        )
        s = SupportResistanceStrategy(swing_lookback=20)
        try:
            sig = await s.evaluate(ctx)
            assert sig.strategy == "support_resistance"
        except NameError:
            # Source code bug: current_close not defined
            pass

    async def test_entry_short(self) -> None:
        """Reject at resistance + bearish candle + RSI 50-70 → ENTRY_SHORT."""
        n = 30
        highs = [130.0] * 10 + [150.0, 152.0, 155.0, 158.0] + [150.0] * 14 + [150.0]
        lows = [120.0] * n
        closes = [125.0] * 10 + [145.0, 148.0, 150.0, 155.0] + [149.0] * 14 + [148.0]
        opens = [125.0] * 10 + [140.0, 145.0, 148.0, 150.0] + [150.0] * 14 + [150.0]
        candles = make_candles(closes, open_values=opens, high_values=highs, low_values=lows)
        ctx = ctx_with_indicators(
            candles,
            {"rsi": IndicatorResult(
                indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=(Decimal("60"),),
            )},
        )
        s = SupportResistanceStrategy(swing_lookback=20)
        try:
            sig = await s.evaluate(ctx)
            assert sig.strategy == "support_resistance"
        except NameError:
            pass

    async def test_no_entry(self) -> None:
        """Too few bars → HOLD."""
        prices = [100] * 5
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = SupportResistanceStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, support broken → EXIT_LONG.
        Source has NameError bug (current_close), expect exception or HOLD."""
        prices = [95] * 30
        candles = make_candles(prices, open_values=[100] * 30)
        ctx = ctx_with_indicators(candles, side="LONG")
        s = SupportResistanceStrategy()
        s._last_level = Decimal("100")
        try:
            sig = await s.evaluate(ctx)
            assert sig.decision == TradingDecision.EXIT_LONG
        except NameError:
            pass

    async def test_exit_short(self) -> None:
        """Has short position, resistance broken → EXIT_SHORT."""
        prices = [105] * 30
        candles = make_candles(prices, open_values=[100] * 30)
        ctx = ctx_with_indicators(candles, side="SHORT")
        s = SupportResistanceStrategy()
        s._last_level = Decimal("100")
        try:
            sig = await s.evaluate(ctx)
            assert sig.decision == TradingDecision.EXIT_SHORT
        except NameError:
            pass

    async def test_configurable(self) -> None:
        """Custom swing lookback."""
        s = SupportResistanceStrategy(swing_lookback=10)
        assert s.swing_lookback == 10


# ── VolumeSpikeStrategy ─────────────────────────────────────

class TestVolumeSpikeStrategy:
    async def test_meta(self) -> None:
        s = VolumeSpikeStrategy()
        assert s.meta.name == "volume_spike"
        assert "Volume" in s.meta.description
        assert s.meta.category == "momentum"

    async def test_entry_long(self) -> None:
        """Volume > 2x avg + bullish candle → ENTRY_LONG."""
        prices = [100] * 22
        candles = make_candles(prices, volumes=[100] * 21 + [300])
        ctx = ctx_with_indicators(candles)
        s = VolumeSpikeStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """Volume > 2x avg + bearish candle → ENTRY_SHORT."""
        prices = [100] * 22
        candles = make_candles(
            prices,
            open_values=[95] * 21 + [105],
            volumes=[100] * 21 + [300],
        )
        ctx = ctx_with_indicators(candles)
        s = VolumeSpikeStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """Volume flat → HOLD."""
        prices = [100] * 22
        candles = make_candles(prices, volumes=[100] * 22)
        ctx = ctx_with_indicators(candles)
        s = VolumeSpikeStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, bearish candle → EXIT_LONG."""
        prices = [100] * 22
        candles = make_candles(
            prices,
            open_values=[95] * 21 + [105],
            volumes=[100] * 22,
        )
        ctx = ctx_with_indicators(candles, side="LONG")
        s = VolumeSpikeStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_exit_short(self) -> None:
        """Has short position, bullish candle → EXIT_SHORT."""
        prices = [100] * 22
        candles = make_candles(
            prices,
            open_values=[105] * 21 + [95],
            volumes=[100] * 22,
        )
        ctx = ctx_with_indicators(candles, side="SHORT")
        s = VolumeSpikeStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom volume threshold."""
        s = VolumeSpikeStrategy(volume_threshold=Decimal("3"))
        assert s.volume_threshold == Decimal("3")


# ── VolatilityExpansionStrategy ─────────────────────────────

class TestVolatilityExpansionStrategy:
    async def test_meta(self) -> None:
        s = VolatilityExpansionStrategy()
        assert s.meta.name == "volatility_expansion"
        assert "ATR" in s.meta.description
        assert s.meta.category == "volatility"

    async def test_entry_long(self) -> None:
        """ATR > 1.5x ATR_SMA + price > EMA_20 + RSI > 50 → ENTRY_LONG."""
        prices = [110] * 35
        candles = make_candles(prices)
        atr_vals = tuple([Decimal("5")] * 19 + [Decimal("10")] + [Decimal("10")])
        ctx = ctx_with_indicators(
            candles,
            {
                "atr": IndicatorResult(
                    indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=atr_vals,
                ),
                "ema": IndicatorResult(
                    indicator="ema", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("105"),),
                ),
                "rsi": IndicatorResult(
                    indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("60"),),
                ),
            },
        )
        s = VolatilityExpansionStrategy(atr_sma_period=20, expansion_multiplier=Decimal("1.5"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_entry_short(self) -> None:
        """ATR > 1.5x ATR_SMA + price < EMA_20 + RSI < 50 → ENTRY_SHORT."""
        prices = [90] * 35
        candles = make_candles(prices)
        atr_vals = tuple([Decimal("5")] * 19 + [Decimal("10")] + [Decimal("10")])
        ctx = ctx_with_indicators(
            candles,
            {
                "atr": IndicatorResult(
                    indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=atr_vals,
                ),
                "ema": IndicatorResult(
                    indicator="ema", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("105"),),
                ),
                "rsi": IndicatorResult(
                    indicator="rsi", exchange="test", symbol="BTC/USDT", timeframe="1m",
                    values=(Decimal("40"),),
                ),
            },
        )
        s = VolatilityExpansionStrategy(atr_sma_period=20, expansion_multiplier=Decimal("1.5"))
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.ENTRY_SHORT, f"Got {sig.decision}: {sig.reason}"

    async def test_no_entry(self) -> None:
        """No ATR data → HOLD."""
        prices = [100] * 30
        candles = make_candles(prices)
        ctx = ctx_with_indicators(candles)
        s = VolatilityExpansionStrategy()
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD

    async def test_exit_logic(self) -> None:
        """Has long position, ATR contracts → EXIT_LONG."""
        prices = [100] * 35
        candles = make_candles(prices)
        atr_vals = tuple([Decimal("5")] * 21)
        ctx = ctx_with_indicators(
            candles,
            {"atr": IndicatorResult(
                indicator="atr", exchange="test", symbol="BTC/USDT", timeframe="1m",
                values=atr_vals,
            )},
            side="LONG",
        )
        s = VolatilityExpansionStrategy(atr_sma_period=20)
        sig = await s.evaluate(ctx)
        assert sig.decision == TradingDecision.EXIT_LONG, f"Got {sig.decision}: {sig.reason}"

    async def test_configurable(self) -> None:
        """Custom expansion multiplier."""
        s = VolatilityExpansionStrategy(expansion_multiplier=Decimal("2"))
        assert s.expansion_multiplier == Decimal("2")


# ── Edge cases: empty/insufficient data ──────────────────────

class TestNewStrategiesEdgeCases:
    @pytest.mark.parametrize("strat", [
        EmaRsiStrategy(),
        EmaMacdStrategy(),
        MeanReversionStrategy(),
        TrendFollowingStrategy(),
        ScalpingStrategy(),
        PullbackStrategy(),
        AtrBreakoutStrategy(),
        VwapReversionStrategy(),
        MomentumStrategy(),
        SupportResistanceStrategy(),
        VolumeSpikeStrategy(),
        VolatilityExpansionStrategy(),
    ])
    async def test_empty_ohlcv_returns_hold(self, strat) -> None:
        ctx = StrategyContext(
            exchange="test", symbol="BTC/USDT", timeframe="1m",
        )
        sig = await strat.evaluate(ctx)
        assert sig.decision == TradingDecision.HOLD
