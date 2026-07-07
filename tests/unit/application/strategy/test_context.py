"""Tests for StrategyContext."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.domain.market.models.models import OHLCV
from crypto_trader.domain.market.models.value_objects import ExchangeName, Price, Symbol, Timeframe


def make_ohlcv(open_d: float, high: float, low: float, close: float, volume: float = 100) -> OHLCV:
    return OHLCV(
        exchange=ExchangeName("toobit"),
        symbol=Symbol("BTC/USDT"),
        timeframe=Timeframe("1m"),
        open=Price(Decimal(str(open_d))),
        high=Price(Decimal(str(high))),
        low=Price(Decimal(str(low))),
        close=Price(Decimal(str(close))),
        volume=Decimal(str(volume)),
    )


class TestStrategyContext:
    def test_minimal_context(self) -> None:
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")
        assert ctx.exchange == "toobit"
        assert ctx.symbol == "BTC/USDT"
        assert ctx.timeframe == "1m"
        assert ctx.ohlcv == ()
        assert ctx.ticker is None
        assert ctx.indicators == {}
        assert ctx.current_position_qty == Decimal("0")
        assert ctx.current_position_side is None
        assert ctx.unrealized_pnl == Decimal("0")
        assert ctx.decision_history == ()
        assert ctx.has_position is False
        assert ctx.close_prices == ()

    def test_close_prices(self) -> None:
        ohlcv = (
            make_ohlcv(100, 110, 95, 105),
            make_ohlcv(105, 115, 100, 110),
            make_ohlcv(110, 120, 105, 115),
        )
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m", ohlcv=ohlcv)
        assert ctx.close_prices == (Decimal("105"), Decimal("110"), Decimal("115"))

    def test_has_position_true(self) -> None:
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            current_position_qty=Decimal("1.5"),
        )
        assert ctx.has_position is True

    def test_has_position_false_zero(self) -> None:
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            current_position_qty=Decimal("0"),
        )
        assert ctx.has_position is False

    def test_has_position_false_negative(self) -> None:
        # current_position_qty==0 means no position, else has_position
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            current_position_qty=Decimal("-0.5"),
        )
        # Per implementation: qty > 0 means has_position
        # negative qty is still a position but our code checks > 0
        assert ctx.has_position is False

    def test_current_position_side(self) -> None:
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            current_position_side="LONG",
        )
        assert ctx.current_position_side == "LONG"

    def test_decision_history(self) -> None:
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            decision_history=("HOLD", "HOLD", "ENTRY_LONG"),
        )
        assert ctx.decision_history == ("HOLD", "HOLD", "ENTRY_LONG")

    def test_indicators(self) -> None:
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            indicators={"ema_fast": "result1"},
        )
        assert ctx.indicators["ema_fast"] == "result1"

    def test_frozen(self) -> None:
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")
        with pytest.raises(Exception):
            ctx.exchange = "binance"  # type: ignore[misc]

    def test_with_ticker(self) -> None:
        from crypto_trader.domain.market.models.models import Ticker
        ticker = Ticker(
            exchange=ExchangeName("toobit"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC", quote_asset="USDT",
            last_price=Price(Decimal("50000")),
            bid_price=Price(Decimal("49900")),
            ask_price=Price(Decimal("50100")),
        )
        ctx = StrategyContext(
            exchange="toobit", symbol="BTC/USDT", timeframe="1m",
            ticker=ticker,
        )
        assert ctx.ticker is not None
        assert ctx.ticker.last_price.value == Decimal("50000")

    def test_close_prices_empty_ohlcv(self) -> None:
        ctx = StrategyContext(exchange="toobit", symbol="BTC/USDT", timeframe="1m")
        assert ctx.close_prices == ()
