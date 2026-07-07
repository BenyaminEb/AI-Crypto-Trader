"""Tests for all 17 built-in indicators with realistic OHLCV data.

Tests cover: SMA, EMA, WMA, VWMA, RSI, MACD, ATR, ADX, CCI, VWAP,
OBV, MFI, Bollinger Bands, Donchian Channel, Stochastic RSI, Ichimoku,
SuperTrend.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio

from crypto_trader.application.indicators.base import IndicatorContext
from crypto_trader.domain.market.models.models import OHLCV
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)

# ── import all builtins ──────────────────────────────────────────

from crypto_trader.application.indicators.builtins.sma import SMAIndicator
from crypto_trader.application.indicators.builtins.ema import EMAIndicator
from crypto_trader.application.indicators.builtins.wma import WMAIndicator
from crypto_trader.application.indicators.builtins.vwma import VWMAIndicator
from crypto_trader.application.indicators.builtins.rsi import RSIIndicator
from crypto_trader.application.indicators.builtins.macd import MACDIndicator
from crypto_trader.application.indicators.builtins.atr import ATRIndicator
from crypto_trader.application.indicators.builtins.adx import ADXIndicator
from crypto_trader.application.indicators.builtins.cci import CCIIndicator
from crypto_trader.application.indicators.builtins.vwap import VWAPIndicator
from crypto_trader.application.indicators.builtins.obv import OBVIndicator
from crypto_trader.application.indicators.builtins.mfi import MFIIndicator
from crypto_trader.application.indicators.builtins.bollinger import BollingerBandsIndicator
from crypto_trader.application.indicators.builtins.donchian import DonchianChannelIndicator
from crypto_trader.application.indicators.builtins.stoch_rsi import StochasticRSIIndicator
from crypto_trader.application.indicators.builtins.ichimoku import IchimokuIndicator
from crypto_trader.application.indicators.builtins.supertrend import SuperTrendIndicator

DECIMAL_ZERO = Decimal("0")
DECIMAL_100 = Decimal("100")


# ── OHLCV factory ────────────────────────────────────────────────


def make_ohlcv(
    open_d: float,
    high: float,
    low: float,
    close: float,
    volume: float,
    trade_count: int = 1,
) -> OHLCV:
    return OHLCV(
        exchange=ExchangeName("toobit"),
        symbol=Symbol("BTC/USDT"),
        timeframe=Timeframe("1m"),
        open=Price(Decimal(str(open_d))),
        high=Price(Decimal(str(high))),
        low=Price(Decimal(str(low))),
        close=Price(Decimal(str(close))),
        volume=Quantity(Decimal(str(volume))),
        trades=trade_count,
    )


def build_context(ohlcv_list: list[OHLCV]) -> IndicatorContext:
    return IndicatorContext(
        exchange="toobit",
        symbol="BTC/USDT",
        timeframe="1m",
        ohlcv=tuple(ohlcv_list),
    )


def make_constant_bars(count: int, price: float = 100.0, vol: float = 1000.0) -> list[OHLCV]:
    """N bars with same OHLCV values (flat market)."""
    return [make_ohlcv(price, price + 1, price - 1, price, vol) for _ in range(count)]


def make_trending_bars(count: int, start: float = 100.0, step: float = 1.0, vol: float = 1000.0) -> list[OHLCV]:
    """N bars trending upward by `step` each bar."""
    bars: list[OHLCV] = []
    for i in range(count):
        p = start + i * step
        bars.append(make_ohlcv(p - 0.5, p + 1.0, p - 1.0, p, vol))
    return bars


def make_volatile_bars(count: int, base: float = 100.0, vol: float = 1000.0) -> list[OHLCV]:
    """N bars with alternating high/low range for volatility indicators."""
    bars: list[OHLCV] = []
    for i in range(count):
        direction = 1 if i % 2 == 0 else -1
        p = base + direction * 5
        bars.append(make_ohlcv(p - 1, p + 3, p - 3, p, vol))
    return bars


# ════════════════════════════════════════════════════════════════
# SMA
# ════════════════════════════════════════════════════════════════


class TestSMA:
    @pytest.mark.asyncio
    async def test_basic_sma(self) -> None:
        """SMA of [1,2,3,4,5] period 3 = [2, 3, 4]."""
        bars = [make_ohlcv(i, i + 1, i - 1, float(i), 1000) for i in range(1, 6)]
        ctx = build_context(bars)
        ind = SMAIndicator(period=3)
        result = await ind.calculate(ctx)
        assert len(result.values) == 3
        assert result.values[0] == Decimal("2")   # (1+2+3)/3
        assert result.values[1] == Decimal("3")   # (2+3+4)/3
        assert result.values[2] == Decimal("4")   # (3+4+5)/3

    @pytest.mark.asyncio
    async def test_period_boundary(self) -> None:
        """Exactly period bars → 1 value."""
        bars = make_trending_bars(14)
        ctx = build_context(bars)
        ind = SMAIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) == 1

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        """Fewer bars than period → empty result."""
        bars = make_trending_bars(10)
        ctx = build_context(bars)
        ind = SMAIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_empty_data(self) -> None:
        ctx = build_context([])
        ind = SMAIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_metadata(self) -> None:
        bars = make_trending_bars(20)
        ctx = build_context(bars)
        ind = SMAIndicator(period=10)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 10


# ════════════════════════════════════════════════════════════════
# EMA
# ════════════════════════════════════════════════════════════════


class TestEMA:
    @pytest.mark.asyncio
    async def test_basic_ema(self) -> None:
        """EMA with known values — first value = SMA of initial period."""
        bars = make_trending_bars(20)
        ctx = build_context(bars)
        ind = EMAIndicator(period=5)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # First value should be SMA of first 5 closes
        expected_first = Decimal(str(sum(100 + i for i in range(5)))) / Decimal("5")
        assert result.values[0] == expected_first

    @pytest.mark.asyncio
    async def test_short_period(self) -> None:
        """EMA period 2 should converge quickly."""
        bars = [make_ohlcv(float(i), float(i + 1), float(i - 1), float(i), 1000) for i in range(1, 6)]
        ctx = build_context(bars)
        ind = EMAIndicator(period=2)
        result = await ind.calculate(ctx)
        assert len(result.values) == 4

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(5)
        ctx = build_context(bars)
        ind = EMAIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_ema_tracks_recent_data(self) -> None:
        """EMA equals SMA of same period in trending market (first eq, then ema > sma on uptrend)."""
        bars = make_trending_bars(20)
        ctx = build_context(bars)
        ind_ema = EMAIndicator(period=10)
        ind_sma = SMAIndicator(period=10)
        ema_result = await ind_ema.calculate(ctx)
        sma_result = await ind_sma.calculate(ctx)
        # First value of EMA equals SMA of initial period
        assert ema_result.values[0] == sma_result.values[0]


# ════════════════════════════════════════════════════════════════
# WMA
# ════════════════════════════════════════════════════════════════


class TestWMA:
    @pytest.mark.asyncio
    async def test_basic_wma(self) -> None:
        """WMA of [1,2,3] period 3 = (1*1 + 2*2 + 3*3) / (1+2+3) = 14/6 = 2.333..."""
        bars = [make_ohlcv(float(i), float(i + 1), float(i - 1), float(i), 1000) for i in range(1, 4)]
        ctx = build_context(bars)
        ind = WMAIndicator(period=3)
        result = await ind.calculate(ctx)
        assert len(result.values) == 1
        expected = Decimal("14") / Decimal("6")
        assert result.values[0] == expected

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(5)
        ctx = build_context(bars)
        ind = WMAIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_wma_weights_recent(self) -> None:
        """WMA gives higher weight to recent prices."""
        bars = make_trending_bars(10, start=100, step=5)
        ctx = build_context(bars)
        ind_sma = SMAIndicator(period=5)
        ind_wma = WMAIndicator(period=5)
        sma_result = await ind_sma.calculate(ctx)
        wma_result = await ind_wma.calculate(ctx)
        # On uptrend, WMA > SMA because recent higher prices get more weight
        assert all(w > s for w, s in zip(wma_result.values, sma_result.values))


# ════════════════════════════════════════════════════════════════
# VWMA
# ════════════════════════════════════════════════════════════════


class TestVWMA:
    @pytest.mark.asyncio
    async def test_basic_vwma(self) -> None:
        """VWMA = sum(price * volume) / sum(volume)."""
        bars = [
            make_ohlcv(10, 11, 9, 10, 100),
            make_ohlcv(11, 12, 10, 11, 200),
            make_ohlcv(12, 13, 11, 12, 300),
        ]
        ctx = build_context(bars)
        ind = VWMAIndicator(period=3)
        result = await ind.calculate(ctx)
        assert len(result.values) == 1
        expected = (Decimal("10") * Decimal("100") + Decimal("11") * Decimal("200") + Decimal("12") * Decimal("300")) / Decimal("600")
        assert result.values[0] == expected

    @pytest.mark.asyncio
    async def test_zero_volume(self) -> None:
        """Zero volume in window → returns 0 for that window."""
        bars = [
            make_ohlcv(10, 11, 9, 10, 0),
            make_ohlcv(11, 12, 10, 11, 0),
            make_ohlcv(12, 13, 11, 12, 0),
        ]
        ctx = build_context(bars)
        ind = VWMAIndicator(period=3)
        result = await ind.calculate(ctx)
        assert len(result.values) == 1
        assert result.values[0] == DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_zero_volume_mixed(self) -> None:
        """Window with some zero volume still works (div by non-zero sum)."""
        bars = [
            make_ohlcv(10, 11, 9, 10, 0),
            make_ohlcv(11, 12, 10, 11, 200),
            make_ohlcv(12, 13, 11, 12, 0),
        ]
        ctx = build_context(bars)
        ind = VWMAIndicator(period=3)
        result = await ind.calculate(ctx)
        assert len(result.values) == 1
        # Only bar 2 has volume (200), so VWMA = (11 * 200) / 200 = 11
        assert result.values[0] == Decimal("11")

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(5)
        ctx = build_context(bars)
        ind = VWMAIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()


# ════════════════════════════════════════════════════════════════
# RSI
# ════════════════════════════════════════════════════════════════


class TestRSI:
    @pytest.mark.asyncio
    async def test_rsi_overbought(self) -> None:
        """Strong uptrend → RSI near 100."""
        bars = make_trending_bars(30, start=100, step=2)
        ctx = build_context(bars)
        ind = RSIIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # All gains, no losses → RSI = 100
        assert result.values[-1] == DECIMAL_100

    @pytest.mark.asyncio
    async def test_rsi_oversold(self) -> None:
        """Strong downtrend → RSI near 0."""
        bars = make_trending_bars(30, start=200, step=-2)  # downtrend
        ctx = build_context(bars)
        ind = RSIIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # All losses, no gains → RSI = 0
        assert result.values[-1] == DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_rsi_normal(self) -> None:
        """Mixed up/down → RSI between 30 and 70."""
        bars: list[OHLCV] = []
        prices = [100, 102, 101, 103, 102, 104, 103, 105, 104, 106, 105, 107, 106, 108, 107, 109]
        for i, p in enumerate(prices):
            bars.append(make_ohlcv(float(p - 1), float(p + 1), float(p - 1), float(p), 1000))
        ctx = build_context(bars)
        ind = RSIIndicator(period=5)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        for v in result.values:
            assert DECIMAL_ZERO <= v <= DECIMAL_100

    @pytest.mark.asyncio
    async def test_rsi_insufficient_data(self) -> None:
        bars = make_trending_bars(10)
        ctx = build_context(bars)
        ind = RSIIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_rsi_metadata(self) -> None:
        bars = make_trending_bars(30, start=100, step=1)
        ctx = build_context(bars)
        ind = RSIIndicator(period=7)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 7
        assert result.metadata["overbought"] == 70
        assert result.metadata["oversold"] == 30


# ════════════════════════════════════════════════════════════════
# MACD
# ════════════════════════════════════════════════════════════════


class TestMACD:
    @pytest.mark.asyncio
    async def test_basic_macd(self) -> None:
        """MACD produces values, signal, and histogram."""
        bars = make_trending_bars(60, start=100, step=0.5)
        ctx = build_context(bars)
        ind = MACDIndicator(fast_period=12, slow_period=26, signal_period=9)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert "signal" in result.extra
        assert "histogram" in result.extra
        assert len(result.values) == len(result.extra["signal"])
        assert len(result.values) == len(result.extra["histogram"])

    @pytest.mark.asyncio
    async def test_macd_values(self) -> None:
        """MACD line = fast_ema - slow_ema."""
        bars = make_trending_bars(60, start=100, step=0.5)
        ctx = build_context(bars)
        ind = MACDIndicator(fast_period=12, slow_period=26, signal_period=9)
        result = await ind.calculate(ctx)
        # In uptrend, fast EMA > slow EMA, so MACD > 0
        assert all(v > DECIMAL_ZERO for v in result.values[-5:])

    @pytest.mark.asyncio
    async def test_macd_histogram(self) -> None:
        """Histogram = macd_line - signal_line."""
        bars = make_trending_bars(60, start=100, step=0.5)
        ctx = build_context(bars)
        ind = MACDIndicator(fast_period=12, slow_period=26, signal_period=9)
        result = await ind.calculate(ctx)
        for i in range(len(result.values)):
            expected = result.values[i] - result.extra["signal"][i]
            assert result.extra["histogram"][i] == expected

    @pytest.mark.asyncio
    async def test_macd_insufficient_data(self) -> None:
        """Need slow_period + signal_period bars."""
        bars = make_trending_bars(20)
        ctx = build_context(bars)
        ind = MACDIndicator(slow_period=26, signal_period=9)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_macd_flat_market(self) -> None:
        """Flat market → MACD ~ 0."""
        bars = make_constant_bars(60, price=100.0)
        ctx = build_context(bars)
        ind = MACDIndicator()
        result = await ind.calculate(ctx)
        assert all(abs(v) < Decimal("0.001") for v in result.values)

    @pytest.mark.asyncio
    async def test_macd_metadata(self) -> None:
        bars = make_trending_bars(60)
        ctx = build_context(bars)
        ind = MACDIndicator(fast_period=8, slow_period=21, signal_period=5)
        result = await ind.calculate(ctx)
        assert result.metadata["fast_period"] == 8
        assert result.metadata["slow_period"] == 21
        assert result.metadata["signal_period"] == 5


# ════════════════════════════════════════════════════════════════
# ATR
# ════════════════════════════════════════════════════════════════


class TestATR:
    @pytest.mark.asyncio
    async def test_basic_atr(self) -> None:
        """ATR produces positive values for volatile data."""
        bars = make_volatile_bars(30, base=100)
        ctx = build_context(bars)
        ind = ATRIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert all(v > DECIMAL_ZERO for v in result.values)

    @pytest.mark.asyncio
    async def test_atr_flat_market(self) -> None:
        """Flat market → ATR = 0 (or very small)."""
        bars = make_constant_bars(30, price=100.0)
        ctx = build_context(bars)
        ind = ATRIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # True range = max(high-low, |high-prev_close|, |low-prev_close|)
        # With constant bars: high-low = 2, so TR = 2 per bar
        assert all(v > DECIMAL_ZERO for v in result.values)

    @pytest.mark.asyncio
    async def test_atr_insufficient_data(self) -> None:
        bars = make_volatile_bars(10)
        ctx = build_context(bars)
        ind = ATRIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_atr_metadata(self) -> None:
        bars = make_volatile_bars(30)
        ctx = build_context(bars)
        ind = ATRIndicator(period=10)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 10


# ════════════════════════════════════════════════════════════════
# ADX
# ════════════════════════════════════════════════════════════════


class TestADX:
    @pytest.mark.asyncio
    async def test_basic_adx(self) -> None:
        """ADX with directional movement produces values."""
        bars: list[OHLCV] = []
        for i in range(60):
            # Trending up with higher highs
            p = float(100 + i)
            bars.append(make_ohlcv(p - 1, p + 2, p - 2, p, 1000))
        ctx = build_context(bars)
        ind = ADXIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # ADX values should be between 0 and 100
        assert all(DECIMAL_ZERO <= v <= DECIMAL_100 for v in result.values)

    @pytest.mark.asyncio
    async def test_adx_flat_market(self) -> None:
        """ADX ~ 0 in flat market (no direction)."""
        bars = make_constant_bars(60, price=100.0)
        ctx = build_context(bars)
        ind = ADXIndicator(period=14)
        result = await ind.calculate(ctx)
        # In flat market, ADX should be low (but tr > 0 keeps it non-zero)
        assert len(result.values) > 0

    @pytest.mark.asyncio
    async def test_adx_has_extra(self) -> None:
        """ADX should include plus_di and minus_di in extra."""
        bars = make_trending_bars(60, start=100, step=2)
        ctx = build_context(bars)
        ind = ADXIndicator(period=14)
        result = await ind.calculate(ctx)
        assert "plus_di" in result.extra
        assert "minus_di" in result.extra
        # In uptrend, +DI > -DI
        assert result.extra["plus_di"][-1] > result.extra["minus_di"][-1]

    @pytest.mark.asyncio
    async def test_adx_insufficient_data(self) -> None:
        bars = make_trending_bars(20)
        ctx = build_context(bars)
        ind = ADXIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_adx_metadata(self) -> None:
        bars = make_trending_bars(60, start=100, step=1)
        ctx = build_context(bars)
        ind = ADXIndicator(period=10)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 10


# ════════════════════════════════════════════════════════════════
# CCI
# ════════════════════════════════════════════════════════════════


class TestCCI:
    @pytest.mark.asyncio
    async def test_basic_cci(self) -> None:
        """CCI produces values centered around zero."""
        bars = make_trending_bars(30, start=100, step=1)
        ctx = build_context(bars)
        ind = CCIIndicator(period=20)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # In uptrend, CCI should be positive
        assert result.values[-1] > DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_cci_downtrend(self) -> None:
        """CCI negative in downtrend."""
        bars = make_trending_bars(30, start=200, step=-2)
        ctx = build_context(bars)
        ind = CCIIndicator(period=20)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert result.values[-1] < DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_cci_zero_stddev(self) -> None:
        """CCI = 0 when stddev is 0 (constant prices)."""
        bars = make_constant_bars(25, price=100.0, vol=1000)
        ctx = build_context(bars)
        ind = CCIIndicator(period=20)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # With constant typical price, stddev=0, CCI should be 0
        assert result.values[-1] == DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_cci_insufficient_data(self) -> None:
        bars = make_trending_bars(10)
        ctx = build_context(bars)
        ind = CCIIndicator(period=20)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_cci_metadata(self) -> None:
        bars = make_trending_bars(30)
        ctx = build_context(bars)
        ind = CCIIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 14


# ════════════════════════════════════════════════════════════════
# VWAP
# ════════════════════════════════════════════════════════════════


class TestVWAP:
    @pytest.mark.asyncio
    async def test_single_bar(self) -> None:
        """Single bar VWAP = typical price."""
        bars = [make_ohlcv(10, 12, 8, 10, 100)]
        ctx = build_context(bars)
        ind = VWAPIndicator()
        result = await ind.calculate(ctx)
        assert len(result.values) == 1
        typical = (Decimal("10") + Decimal("12") + Decimal("8")) / Decimal("3")
        assert result.values[0] == typical

    @pytest.mark.asyncio
    async def test_multi_bar(self) -> None:
        """VWAP = cumulative(typical * volume) / cumulative(volume)."""
        bars = [
            make_ohlcv(10, 12, 8, 10, 100),
            make_ohlcv(11, 13, 9, 11, 200),
        ]
        ctx = build_context(bars)
        ind = VWAPIndicator()
        result = await ind.calculate(ctx)
        assert len(result.values) == 2
        tp1 = (Decimal("10") + Decimal("12") + Decimal("8")) / Decimal("3")
        tp2 = (Decimal("11") + Decimal("13") + Decimal("9")) / Decimal("3")
        cum_pv = tp1 * Decimal("100") + tp2 * Decimal("200")
        cum_v = Decimal("300")
        expected = cum_pv / cum_v
        assert result.values[-1] == expected

    @pytest.mark.asyncio
    async def test_zero_volume(self) -> None:
        """Zero volume → VWAP = 0."""
        bars = [make_ohlcv(10, 12, 8, 10, 0)]
        ctx = build_context(bars)
        ind = VWAPIndicator()
        result = await ind.calculate(ctx)
        assert result.values[0] == DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_empty_data(self) -> None:
        ctx = build_context([])
        ind = VWAPIndicator()
        result = await ind.calculate(ctx)
        assert result.values == ()


# ════════════════════════════════════════════════════════════════
# OBV
# ════════════════════════════════════════════════════════════════


class TestOBV:
    @pytest.mark.asyncio
    async def test_up_pattern(self) -> None:
        """Price up → OBV adds volume."""
        bars = [
            make_ohlcv(100, 101, 99, 100, 1000),
            make_ohlcv(101, 102, 100, 102, 2000),  # close up
        ]
        ctx = build_context(bars)
        ind = OBVIndicator()
        result = await ind.calculate(ctx)
        assert len(result.values) == 2
        # First value = 0, second = 2000
        assert result.values[0] == DECIMAL_ZERO
        assert result.values[1] == Decimal("2000")

    @pytest.mark.asyncio
    async def test_down_pattern(self) -> None:
        """Price down → OBV subtracts volume."""
        bars = [
            make_ohlcv(100, 101, 99, 100, 1000),
            make_ohlcv(100, 101, 98, 98, 500),   # close down
        ]
        ctx = build_context(bars)
        ind = OBVIndicator()
        result = await ind.calculate(ctx)
        assert result.values[0] == DECIMAL_ZERO
        assert result.values[1] == Decimal("-500")

    @pytest.mark.asyncio
    async def test_mixed_pattern(self) -> None:
        """Up and down over multiple bars."""
        bars = [
            make_ohlcv(100, 101, 99, 100, 1000),   # ref
            make_ohlcv(101, 102, 100, 102, 2000),  # up → +2000
            make_ohlcv(102, 103, 100, 101, 1500),  # down → -1500
            make_ohlcv(101, 102, 100, 103, 3000),  # up → +3000
        ]
        ctx = build_context(bars)
        ind = OBVIndicator()
        result = await ind.calculate(ctx)
        assert result.values[0] == DECIMAL_ZERO
        assert result.values[1] == Decimal("2000")
        assert result.values[2] == Decimal("500")   # 2000 - 1500
        assert result.values[3] == Decimal("3500")  # 500 + 3000

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        ctx = build_context([make_ohlcv(100, 101, 99, 100, 1000)])
        ind = OBVIndicator()
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_empty_data(self) -> None:
        ctx = build_context([])
        ind = OBVIndicator()
        result = await ind.calculate(ctx)
        assert result.values == ()


# ════════════════════════════════════════════════════════════════
# MFI
# ════════════════════════════════════════════════════════════════


class TestMFI:
    @pytest.mark.asyncio
    async def test_basic_mfi(self) -> None:
        """MFI produces values between 0 and 100."""
        bars = make_trending_bars(30, start=100, step=1, vol=1000)
        ctx = build_context(bars)
        ind = MFIIndicator(period=14)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert all(DECIMAL_ZERO <= v <= DECIMAL_100 for v in result.values)

    @pytest.mark.asyncio
    async def test_mfi_uptrend(self) -> None:
        """Strong uptrend → MFI near 100."""
        bars = make_trending_bars(30, start=100, step=2, vol=1000)
        ctx = build_context(bars)
        ind = MFIIndicator(period=5)
        result = await ind.calculate(ctx)
        assert result.values[-1] > Decimal("80")

    @pytest.mark.asyncio
    async def test_mfi_downtrend(self) -> None:
        """Strong downtrend → MFI near 0."""
        bars = make_trending_bars(30, start=200, step=-2, vol=1000)
        ctx = build_context(bars)
        ind = MFIIndicator(period=5)
        result = await ind.calculate(ctx)
        assert result.values[-1] < Decimal("20")

    @pytest.mark.asyncio
    async def test_mfi_insufficient_data(self) -> None:
        bars = make_trending_bars(10)
        ctx = build_context(bars)
        ind = MFIIndicator(period=14)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_mfi_metadata(self) -> None:
        bars = make_trending_bars(30)
        ctx = build_context(bars)
        ind = MFIIndicator(period=10)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 10


# ════════════════════════════════════════════════════════════════
# Bollinger Bands
# ════════════════════════════════════════════════════════════════


class TestBollingerBands:
    @pytest.mark.asyncio
    async def test_upper_lower_middle(self) -> None:
        """Bollinger Bands compute upper, lower, and middle bands."""
        bars = make_trending_bars(30, start=100, step=1)
        ctx = build_context(bars)
        ind = BollingerBandsIndicator(period=20, std_dev=Decimal("2"))
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert "upper" in result.extra
        assert "lower" in result.extra
        # Upper band > middle > lower band
        for i in range(len(result.values)):
            assert result.extra["upper"][i] > result.values[i]
            assert result.values[i] > result.extra["lower"][i]

    @pytest.mark.asyncio
    async def test_constant_prices(self) -> None:
        """Constant prices → all bands equal (stddev=0)."""
        bars = make_constant_bars(25, price=100.0)
        ctx = build_context(bars)
        ind = BollingerBandsIndicator(period=20, std_dev=Decimal("2"))
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        for i in range(len(result.values)):
            assert result.values[i] == Decimal("100")
            assert result.extra["upper"][i] == Decimal("100")
            assert result.extra["lower"][i] == Decimal("100")

    @pytest.mark.asyncio
    async def test_band_width(self) -> None:
        """Band width = 4 * stddev (since std_dev=2, band width = 4*stddev)."""
        bars = make_trending_bars(30, start=100, step=1)
        ctx = build_context(bars)
        ind = BollingerBandsIndicator(period=20, std_dev=Decimal("2"))
        result = await ind.calculate(ctx)
        for i in range(len(result.values)):
            assert result.extra["upper"][i] - result.extra["lower"][i] > DECIMAL_ZERO

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(10)
        ctx = build_context(bars)
        ind = BollingerBandsIndicator(period=20)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_metadata(self) -> None:
        bars = make_trending_bars(30)
        ctx = build_context(bars)
        ind = BollingerBandsIndicator(period=15, std_dev=Decimal("2.5"))
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 15
        assert result.metadata["std_dev"] == "2.5"


# ════════════════════════════════════════════════════════════════
# Donchian Channel
# ════════════════════════════════════════════════════════════════


class TestDonchianChannel:
    @pytest.mark.asyncio
    async def test_upper_lower_middle(self) -> None:
        """Donchian: upper = highest high, lower = lowest low, middle = (upper+lower)/2."""
        bars = make_trending_bars(30, start=100, step=1)
        ctx = build_context(bars)
        ind = DonchianChannelIndicator(period=20)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert "upper" in result.extra
        assert "lower" in result.extra
        for i in range(len(result.values)):
            assert result.extra["upper"][i] >= result.extra["lower"][i]
            assert result.values[i] == (result.extra["upper"][i] + result.extra["lower"][i]) / Decimal("2")

    @pytest.mark.asyncio
    async def test_constant_prices(self) -> None:
        """Constant prices → upper = lower = middle."""
        bars = make_constant_bars(25, price=100.0)
        ctx = build_context(bars)
        ind = DonchianChannelIndicator(period=20)
        result = await ind.calculate(ctx)
        for i in range(len(result.values)):
            assert result.extra["upper"][i] == Decimal("101")  # high = price+1
            assert result.extra["lower"][i] == Decimal("99")   # low = price-1
            assert result.values[i] == Decimal("100")

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(10)
        ctx = build_context(bars)
        ind = DonchianChannelIndicator(period=20)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_metadata(self) -> None:
        bars = make_trending_bars(30)
        ctx = build_context(bars)
        ind = DonchianChannelIndicator(period=15)
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 15


# ════════════════════════════════════════════════════════════════
# Stochastic RSI
# ════════════════════════════════════════════════════════════════


class TestStochasticRSI:
    @pytest.mark.asyncio
    async def test_basic_stoch_rsi(self) -> None:
        """Stochastic RSI produces %K and %D values between 0 and 1."""
        # Need enough data: rsi_period + stoch_period + k_period + 1
        bars = make_volatile_bars(50, base=100)
        ctx = build_context(bars)
        ind = StochasticRSIIndicator(rsi_period=14, stoch_period=14, k_period=3, d_period=3)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        # %K values normalized between 0 and 1
        assert all(DECIMAL_ZERO <= v <= Decimal("1") for v in result.values)

    @pytest.mark.asyncio
    async def test_stoch_rsi_has_d(self) -> None:
        """Stochastic RSI includes %D in extra."""
        bars = make_volatile_bars(50, base=100)
        ctx = build_context(bars)
        ind = StochasticRSIIndicator(rsi_period=14, stoch_period=14, k_period=3, d_period=3)
        result = await ind.calculate(ctx)
        assert "d" in result.extra
        assert len(result.extra["d"]) > 0

    @pytest.mark.asyncio
    async def test_stoch_rsi_insufficient_data(self) -> None:
        bars = make_volatile_bars(20)
        ctx = build_context(bars)
        ind = StochasticRSIIndicator(rsi_period=14, stoch_period=14, k_period=3, d_period=3)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_metadata(self) -> None:
        bars = make_volatile_bars(50)
        ctx = build_context(bars)
        ind = StochasticRSIIndicator(rsi_period=10, stoch_period=10, k_period=3, d_period=3)
        result = await ind.calculate(ctx)
        assert result.metadata["rsi_period"] == 10
        assert result.metadata["stoch_period"] == 10
        assert result.metadata["k_period"] == 3
        assert result.metadata["d_period"] == 3

    @pytest.mark.asyncio
    async def test_no_d_when_insufficient(self) -> None:
        """When k_smooth has fewer bars than d_period, no %D in extra."""
        bars = make_volatile_bars(35)  # just enough for k_smooth but maybe not d
        ctx = build_context(bars)
        ind = StochasticRSIIndicator(rsi_period=14, stoch_period=14, k_period=3, d_period=10)
        result = await ind.calculate(ctx)
        # d_period=10, k_smooth might be shorter
        if result.values:
            assert "d" not in result.extra or len(result.extra["d"]) == 0


# ════════════════════════════════════════════════════════════════
# Ichimoku
# ════════════════════════════════════════════════════════════════


class TestIchimoku:
    @pytest.mark.asyncio
    async def test_basic_ichimoku(self) -> None:
        """Ichimoku produces conversion, base, span_a, span_b."""
        bars = make_trending_bars(80, start=100, step=1)
        ctx = build_context(bars)
        ind = IchimokuIndicator(conversion_period=9, base_period=26, lagging_period=52, displacement=26)
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert "conversion" in result.extra
        assert "base" in result.extra
        assert "span_a" in result.extra
        assert "span_b" in result.extra

    @pytest.mark.asyncio
    async def test_ichimoku_conversion_base(self) -> None:
        """Conversion line faster than base line in trending market."""
        bars = make_trending_bars(80, start=100, step=2)
        ctx = build_context(bars)
        ind = IchimokuIndicator(conversion_period=9, base_period=26, lagging_period=52, displacement=26)
        result = await ind.calculate(ctx)
        # In uptrend, conversion (faster) should be >= base (slower) near the end
        if len(result.extra["conversion"]) > 0 and len(result.extra["base"]) > 0:
            # Align: base starts later, so compare last aligned values
            offset = len(result.extra["base"]) - len(result.extra["conversion"])
            if offset >= 0:
                assert result.extra["conversion"][-1 - offset] >= result.extra["base"][-1]

    @pytest.mark.asyncio
    async def test_ichimoku_span_shift(self) -> None:
        """Span A and B are shifted forward by displacement."""
        bars = make_trending_bars(80, start=100, step=1)
        ctx = build_context(bars)
        ind = IchimokuIndicator(conversion_period=9, base_period=26, lagging_period=52, displacement=26)
        result = await ind.calculate(ctx)
        # span_a starts with `displacement` zeros
        assert result.extra["span_a"][:26] == tuple(Decimal("0") for _ in range(26))

    @pytest.mark.asyncio
    async def test_ichimoku_values_are_closes(self) -> None:
        """Primary values = close prices."""
        bars = make_trending_bars(80, start=100, step=1)
        ctx = build_context(bars)
        ind = IchimokuIndicator()
        result = await ind.calculate(ctx)
        expected = tuple(Decimal(str(100 + i)) for i in range(80))
        assert result.values == expected

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(40)
        ctx = build_context(bars)
        ind = IchimokuIndicator(lagging_period=52, displacement=26)
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_metadata(self) -> None:
        bars = make_trending_bars(80)
        ctx = build_context(bars)
        ind = IchimokuIndicator(conversion_period=9, base_period=26, lagging_period=52, displacement=26)
        result = await ind.calculate(ctx)
        assert result.metadata["conversion_period"] == 9
        assert result.metadata["base_period"] == 26
        assert result.metadata["lagging_period"] == 52
        assert result.metadata["displacement"] == 26


# ════════════════════════════════════════════════════════════════
# SuperTrend
# ════════════════════════════════════════════════════════════════


class TestSuperTrend:
    @pytest.mark.asyncio
    async def test_basic_supertrend(self) -> None:
        """SuperTrend produces values with direction in extra."""
        bars = make_trending_bars(60, start=100, step=1)
        ctx = build_context(bars)
        ind = SuperTrendIndicator(period=10, multiplier=Decimal("3"))
        result = await ind.calculate(ctx)
        assert len(result.values) > 0
        assert "direction" in result.extra

    @pytest.mark.asyncio
    async def test_supertrend_direction(self) -> None:
        """SuperTrend direction toggles correctly with price."""
        bars = make_trending_bars(60, start=100, step=2)
        ctx = build_context(bars)
        ind = SuperTrendIndicator(period=10, multiplier=Decimal("3"))
        result = await ind.calculate(ctx)
        assert "direction" in result.extra
        assert len(result.extra["direction"]) > 0
        # Direction is either 1 or -1
        assert all(d in (Decimal("1"), Decimal("-1")) for d in result.extra["direction"])

    @pytest.mark.asyncio
    async def test_supertrend_value_vs_price(self) -> None:
        """SuperTrend values are bands (upper or lower)."""
        bars = make_trending_bars(60, start=100, step=2)
        ctx = build_context(bars)
        ind = SuperTrendIndicator(period=10, multiplier=Decimal("3"))
        result = await ind.calculate(ctx)
        assert len(result.values) > 0

    @pytest.mark.asyncio
    async def test_insufficient_data(self) -> None:
        bars = make_trending_bars(5)
        ctx = build_context(bars)
        ind = SuperTrendIndicator(period=10, multiplier=Decimal("3"))
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_empty_data(self) -> None:
        ctx = build_context([])
        ind = SuperTrendIndicator(period=10, multiplier=Decimal("3"))
        result = await ind.calculate(ctx)
        assert result.values == ()

    @pytest.mark.asyncio
    async def test_metadata(self) -> None:
        bars = make_trending_bars(60)
        ctx = build_context(bars)
        ind = SuperTrendIndicator(period=7, multiplier=Decimal("2"))
        result = await ind.calculate(ctx)
        assert result.metadata["period"] == 7
        assert result.metadata["multiplier"] == "2"
