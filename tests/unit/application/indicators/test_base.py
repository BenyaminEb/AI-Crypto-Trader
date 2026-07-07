"""Tests for IndicatorContext, IndicatorResult, IndicatorMeta."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.indicators.base import (
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.domain.market.models.models import OHLCV, Ticker, Trade
from crypto_trader.domain.market.models.enums import OrderSide
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ── helpers ──────────────────────────────────────────────────────


def make_ohlcv(
    open_d: float, high: float, low: float, close: float, volume: float, trade_count: int = 1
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


def make_ctx(
    ohlcv: tuple[OHLCV, ...] = (),
    exchange: str = "toobit",
    symbol: str = "BTC/USDT",
    timeframe: str = "1m",
) -> IndicatorContext:
    return IndicatorContext(
        exchange=exchange,
        symbol=symbol,
        timeframe=timeframe,
        ohlcv=ohlcv,
    )


# ── IndicatorMeta ────────────────────────────────────────────────


class TestIndicatorMeta:
    def test_default_values(self) -> None:
        meta = IndicatorMeta(name="test_indicator")
        assert meta.name == "test_indicator"
        assert meta.version == "1.0.0"
        assert meta.description == ""
        assert meta.category == "trend"
        assert meta.min_periods == 1
        assert meta.timeout_ms == 1000
        assert meta.tags == ()

    def test_all_fields(self) -> None:
        meta = IndicatorMeta(
            name="rsi",
            version="2.0.0",
            description="Relative Strength Index",
            category="momentum",
            min_periods=14,
            timeout_ms=500,
            tags=("momentum", "oscillator"),
        )
        assert meta.name == "rsi"
        assert meta.version == "2.0.0"
        assert meta.description == "Relative Strength Index"
        assert meta.category == "momentum"
        assert meta.min_periods == 14
        assert meta.timeout_ms == 500
        assert meta.tags == ("momentum", "oscillator")

    def test_frozen(self) -> None:
        meta = IndicatorMeta(name="test")
        with pytest.raises(AttributeError):
            meta.name = "changed"  # type: ignore[misc]

    def test_hashable(self) -> None:
        meta = IndicatorMeta(name="test")
        d: dict[IndicatorMeta, str] = {meta: "value"}
        assert d[meta] == "value"


# ── IndicatorContext ─────────────────────────────────────────────


class TestIndicatorContext:
    def test_minimal_context(self) -> None:
        ctx = make_ctx()
        assert ctx.exchange == "toobit"
        assert ctx.symbol == "BTC/USDT"
        assert ctx.timeframe == "1m"
        assert ctx.ohlcv == ()
        assert ctx.ticker is None
        assert ctx.trades == ()
        assert isinstance(ctx.timestamp, datetime)

    def test_close_prices(self) -> None:
        bars = (
            make_ohlcv(100, 105, 99, 102, 1000),
            make_ohlcv(102, 107, 101, 105, 1500),
        )
        ctx = make_ctx(bars)
        assert ctx.close_prices == (Decimal("102"), Decimal("105"))

    def test_high_prices(self) -> None:
        bars = (
            make_ohlcv(100, 105, 99, 102, 1000),
            make_ohlcv(102, 107, 101, 105, 1500),
        )
        ctx = make_ctx(bars)
        assert ctx.high_prices == (Decimal("105"), Decimal("107"))

    def test_low_prices(self) -> None:
        bars = (
            make_ohlcv(100, 105, 99, 102, 1000),
            make_ohlcv(102, 107, 101, 105, 1500),
        )
        ctx = make_ctx(bars)
        assert ctx.low_prices == (Decimal("99"), Decimal("101"))

    def test_open_prices(self) -> None:
        bars = (
            make_ohlcv(100, 105, 99, 102, 1000),
            make_ohlcv(102, 107, 101, 105, 1500),
        )
        ctx = make_ctx(bars)
        assert ctx.open_prices == (Decimal("100"), Decimal("102"))

    def test_volumes(self) -> None:
        bars = (
            make_ohlcv(100, 105, 99, 102, 1000),
            make_ohlcv(102, 107, 101, 105, 1500),
        )
        ctx = make_ctx(bars)
        volumes = ctx.volumes
        assert len(volumes) == 2

    def test_ohlcv_count(self) -> None:
        ctx = make_ctx()
        assert ctx.ohlcv_count == 0

        bars = tuple(make_ohlcv(100 + i, 105 + i, 99 + i, 102 + i, 1000) for i in range(5))
        ctx = make_ctx(bars)
        assert ctx.ohlcv_count == 5

    def test_empty_ohlcv_properties(self) -> None:
        ctx = make_ctx()
        assert ctx.close_prices == ()
        assert ctx.high_prices == ()
        assert ctx.low_prices == ()
        assert ctx.open_prices == ()
        assert ctx.volumes == ()

    def test_frozen_context(self) -> None:
        ctx = make_ctx()
        with pytest.raises(AttributeError):
            ctx.exchange = "changed"  # type: ignore[misc]

    def test_with_ticker(self) -> None:
        ticker = Ticker(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price(Decimal("50000")),
            bid_price=Price(Decimal("49950")),
            ask_price=Price(Decimal("50050")),
        )
        ctx = IndicatorContext(
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            ticker=ticker,
        )
        assert ctx.ticker is not None
        assert ctx.ticker.last_price.value == Decimal("50000")

    def test_with_trades(self) -> None:
        trades = (
            Trade(
                exchange=ExchangeName("toobit"),
                symbol=Symbol("BTC/USDT"),
                trade_id="1",
                side=OrderSide.BUY,
                price=Price(Decimal("50000")),
                quantity=Quantity(Decimal("0.1")),
            ),
        )
        ctx = IndicatorContext(
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            trades=trades,
        )
        assert len(ctx.trades) == 1
        assert ctx.trades[0].trade_id == "1"


# ── IndicatorResult ──────────────────────────────────────────────


class TestIndicatorResult:
    def test_minimal_result(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
        )
        assert result.indicator == "sma"
        assert result.exchange == "toobit"
        assert result.symbol == "BTC/USDT"
        assert result.timeframe == "1m"
        assert result.values == ()
        assert result.extra == {}
        assert result.metadata == {}
        assert result.cached is False

    def test_with_values(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            values=(Decimal("100"), Decimal("102"), Decimal("105")),
        )
        assert result.values == (Decimal("100"), Decimal("102"), Decimal("105"))

    def test_current_value(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            values=(Decimal("100"), Decimal("102"), Decimal("105")),
        )
        assert result.current_value == Decimal("105")

    def test_current_value_empty(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            values=(),
        )
        assert result.current_value is None

    def test_extra_dict(self) -> None:
        result = IndicatorResult(
            indicator="bollinger_bands",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            values=(Decimal("100"),),
            extra={
                "upper": (Decimal("110"),),
                "lower": (Decimal("90"),),
            },
        )
        assert result.extra["upper"] == (Decimal("110"),)
        assert result.extra["lower"] == (Decimal("90"),)

    def test_metadata(self) -> None:
        result = IndicatorResult(
            indicator="rsi",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            values=(Decimal("55"),),
            metadata={"period": 14, "overbought": 70, "oversold": 30},
        )
        assert result.metadata["period"] == 14
        assert result.metadata["overbought"] == 70

    def test_cached_flag(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            cached=True,
        )
        assert result.cached is True

    def test_to_dict(self) -> None:
        ts = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
            timestamp=ts,
            values=(Decimal("100"), Decimal("102"), Decimal("105")),
            cached=True,
        )
        d = result.to_dict()
        assert d["indicator"] == "sma"
        assert d["exchange"] == "toobit"
        assert d["symbol"] == "BTC/USDT"
        assert d["timeframe"] == "1m"
        assert d["current_value"] == "105"
        assert d["cached"] is True
        assert d["timestamp"] == "2025-01-01T12:00:00+00:00"

    def test_to_dict_empty_values(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
        )
        d = result.to_dict()
        assert d["current_value"] is None

    def test_frozen(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
        )
        with pytest.raises(AttributeError):
            result.indicator = "changed"  # type: ignore[misc]

    def test_timestamp_defaults(self) -> None:
        result = IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1m",
        )
        assert isinstance(result.timestamp, datetime)
        assert result.timestamp.tzinfo is not None
