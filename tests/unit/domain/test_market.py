"""Tests for market domain entities and value objects."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.domain.market.entities import Exchange, OrderBook, OrderBookLevel, Symbol
from crypto_trader.domain.market.value_objects import (
    CandleInterval,
    ExchangeType,
    Price,
    SymbolCode,
    Volume,
)


class TestSymbolCode:
    """Tests for SymbolCode value object."""

    def test_from_string_with_separator(self) -> None:
        code = SymbolCode.from_string("BTC/USDT")
        assert code.base == "BTC"
        assert code.quote == "USDT"
        assert code.code == "BTC/USDT"

    def test_from_string_flat(self) -> None:
        code = SymbolCode.from_string("BTCUSDT")
        assert code.base == "BTC"
        assert code.quote == "USDT"

    def test_normalization(self) -> None:
        code = SymbolCode(base="btc", quote="usdt")
        assert code.base == "BTC"
        assert code.quote == "USDT"

    def test_equality(self) -> None:
        code1 = SymbolCode.from_string("BTC/USDT")
        code2 = SymbolCode.from_string("BTC/USDT")
        assert code1 == code2


class TestPrice:
    """Tests for Price value object."""

    def test_creation(self) -> None:
        price = Price(Decimal("50000.00"))
        assert price.value == Decimal("50000.00")

    def test_negative_price_raises(self) -> None:
        with pytest.raises(ValueError, match="negative"):
            Price(Decimal("-1"))


class TestVolume:
    """Tests for Volume value object."""

    def test_creation(self) -> None:
        volume = Volume(Decimal("100.5"))
        assert volume.value == Decimal("100.5")

    def test_negative_volume_raises(self) -> None:
        with pytest.raises(ValueError, match="negative"):
            Volume(Decimal("-1"))


class TestSymbol:
    """Tests for Symbol entity."""

    def test_creation(self) -> None:
        code = SymbolCode.from_string("BTC/USDT")
        symbol = Symbol(
            code=code,
            exchange_id="binance-1",
            base_asset="BTC",
            quote_asset="USDT",
        )
        assert symbol.code == code
        assert symbol.is_active
        assert symbol.status == "TRADING"

    def test_deactivate(self) -> None:
        code = SymbolCode.from_string("ETH/USDT")
        symbol = Symbol(
            code=code,
            exchange_id="binance-1",
            base_asset="ETH",
            quote_asset="USDT",
        )
        symbol.deactivate("MAINTENANCE")
        assert not symbol.is_active
        assert symbol.status == "MAINTENANCE"

    def test_activate(self) -> None:
        code = SymbolCode.from_string("SOL/USDT")
        symbol = Symbol(
            code=code,
            exchange_id="binance-1",
            base_asset="SOL",
            quote_asset="USDT",
        )
        symbol.deactivate()
        symbol.activate()
        assert symbol.is_active
        assert symbol.status == "TRADING"


class TestExchange:
    """Tests for Exchange entity."""

    def test_creation(self) -> None:
        exchange = Exchange(
            name="Binance",
            exchange_type=ExchangeType.BINANCE,
        )
        assert exchange.name == "Binance"
        assert exchange.exchange_type == ExchangeType.BINANCE


class TestOrderBook:
    """Tests for OrderBook data object."""

    def test_spread(self) -> None:
        book = OrderBook(
            symbol="BTC/USDT",
            exchange="BINANCE",
            bids=[OrderBookLevel(price=Decimal("50000"), quantity=Decimal("1"))],
            asks=[OrderBookLevel(price=Decimal("50010"), quantity=Decimal("1"))],
            timestamp=datetime.now(timezone.utc),
        )
        assert book.spread() == Decimal("10")

    def test_mid_price(self) -> None:
        book = OrderBook(
            symbol="BTC/USDT",
            exchange="BINANCE",
            bids=[OrderBookLevel(price=Decimal("50000"), quantity=Decimal("1"))],
            asks=[OrderBookLevel(price=Decimal("50010"), quantity=Decimal("1"))],
            timestamp=datetime.now(timezone.utc),
        )
        assert book.mid_price() == Decimal("50005")
