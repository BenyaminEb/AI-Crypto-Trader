"""Exhaustive unit tests for canonical market data models.

Target: >95% coverage of the ``market/models/`` package.

Test categories:
- Value object validation (success + failure)
- Enum values and members
- Canonical model construction (success + failure)
- Immutability
- Equality and inequality
- Serialisation (str/repr)
- Edge cases (boundary values, None handling)
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.domain.common.exceptions import DomainValidationError
from crypto_trader.domain.market.models.enums import AssetType, MarketType, OrderSide
from crypto_trader.domain.market.models.models import (
    FundingRate,
    Liquidation,
    OHLCV,
    OpenInterest,
    OrderBook,
    OrderBookLevel,
    Ticker,
    Trade,
)
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Money,
    Percentage,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

NOW = datetime.now(timezone.utc)
TS = NOW


@pytest.fixture
def sample_ticker() -> Ticker:
    return Ticker(
        exchange=ExchangeName("toobit"),
        symbol=Symbol("BTC/USDT"),
        base_asset="BTC",
        quote_asset="USDT",
        last_price=Price("67100"),
        bid_price=Price("67000"),
        ask_price=Price("67200"),
        timestamp=TS,
    )


@pytest.fixture
def sample_ohlcv() -> OHLCV:
    return OHLCV(
        exchange=ExchangeName("mexc"),
        symbol=Symbol("ETH/USDT"),
        timeframe=Timeframe("5m"),
        open=Price("3500"),
        high=Price("3510"),
        low=Price("3490"),
        close=Price("3505"),
        volume=Quantity("100"),
        open_time=TS,
        close_time=TS,
    )


@pytest.fixture
def sample_trade() -> Trade:
    return Trade(
        exchange=ExchangeName("bitunix"),
        symbol=Symbol("BTC/USDT"),
        trade_id="tx_001",
        side=OrderSide.BUY,
        price=Price("67100"),
        quantity=Quantity("0.5"),
        timestamp=TS,
    )


@pytest.fixture
def sample_order_book() -> OrderBook:
    return OrderBook(
        exchange=ExchangeName("lbank"),
        symbol=Symbol("BTC/USDT"),
        bids=(
            OrderBookLevel(price=Price("67000"), quantity=Quantity("1.0")),
            OrderBookLevel(price=Price("66900"), quantity=Quantity("2.0")),
        ),
        asks=(
            OrderBookLevel(price=Price("67100"), quantity=Quantity("0.5")),
        ),
        timestamp=TS,
    )


@pytest.fixture
def sample_funding_rate() -> FundingRate:
    return FundingRate(
        exchange=ExchangeName("kcex"),
        symbol=Symbol("BTC/USDT"),
        funding_rate=Decimal("0.0001"),
        funding_time=TS,
    )


@pytest.fixture
def sample_open_interest() -> OpenInterest:
    return OpenInterest(
        exchange=ExchangeName("ourbit"),
        symbol=Symbol("BTC/USDT"),
        open_interest=Quantity("500.5"),
        timestamp=TS,
    )


@pytest.fixture
def sample_liquidation() -> Liquidation:
    return Liquidation(
        exchange=ExchangeName("toobit"),
        symbol=Symbol("BTC/USDT"),
        side=OrderSide.SELL,
        price=Price("65000"),
        quantity=Quantity("0.1"),
        timestamp=TS,
    )


# ═══════════════════════════════════════════════════════════════
# Enums
# ═══════════════════════════════════════════════════════════════


class TestOrderSide:
    """Tests for the OrderSide enum."""

    def test_values(self) -> None:
        assert OrderSide.BUY.value == "BUY"
        assert OrderSide.SELL.value == "SELL"

    def test_all_members_covered(self) -> None:
        assert {m.value for m in OrderSide} == {"BUY", "SELL"}


class TestMarketType:
    """Tests for the MarketType enum."""

    def test_values(self) -> None:
        assert MarketType.SPOT.value == "SPOT"
        assert MarketType.FUTURES.value == "FUTURES"
        assert MarketType.MARGIN.value == "MARGIN"
        assert MarketType.OPTIONS.value == "OPTIONS"

    def test_all_members_covered(self) -> None:
        assert {m.value for m in MarketType} == {"SPOT", "FUTURES", "MARGIN", "OPTIONS"}


class TestAssetType:
    """Tests for the AssetType enum."""

    def test_values(self) -> None:
        assert AssetType.CRYPTO.value == "CRYPTO"
        assert AssetType.FIAT.value == "FIAT"
        assert AssetType.TOKEN.value == "TOKEN"
        assert AssetType.STABLE_COIN.value == "STABLE_COIN"

    def test_all_members_covered(self) -> None:
        assert {m.value for m in AssetType} == {"CRYPTO", "FIAT", "TOKEN", "STABLE_COIN"}


# ═══════════════════════════════════════════════════════════════
# Value Objects
# ═══════════════════════════════════════════════════════════════

# ── Symbol ─────────────────────────────────────────────────────


class TestSymbol:
    """Tests for the Symbol value object."""

    @pytest.mark.parametrize("valid", [
        "BTC/USDT", "ETH/BTC", "SOL/USD", "XRP/BNB",
        "1000PEPE/USDT", "AAVE/ETH", "DOGE/USDT",
    ])
    def test_valid_symbols(self, valid: str) -> None:
        s = Symbol(valid)
        assert s.value == valid

    @pytest.mark.parametrize("invalid", [
        "", "BTCUSDT", "BTC-USDT", "btc/usdt",
        "BTC/", "/USDT", "A/B", "ABCDEFGHIJK/LONG",
        None, " ", "BTC/ USD",
    ])
    def test_invalid_symbols(self, invalid: str | None) -> None:
        with pytest.raises(DomainValidationError):
            Symbol(invalid)  # type: ignore[arg-type]

    def test_base_and_quote(self) -> None:
        s = Symbol("BTC/USDT")
        assert s.base == "BTC"
        assert s.quote == "USDT"

    def test_flat(self) -> None:
        s = Symbol("BTC/USDT")
        assert s.flat == "BTCUSDT"

    def test_str(self) -> None:
        assert str(Symbol("BTC/USDT")) == "BTC/USDT"

    def test_repr(self) -> None:
        assert repr(Symbol("BTC/USDT")) == "Symbol(BTC/USDT)"

    def test_equality(self) -> None:
        assert Symbol("BTC/USDT") == Symbol("BTC/USDT")
        assert Symbol("BTC/USDT") != Symbol("ETH/USDT")

    def test_hash(self) -> None:
        assert hash(Symbol("BTC/USDT")) == hash(Symbol("BTC/USDT"))

    def test_immutable(self) -> None:
        s = Symbol("BTC/USDT")
        with pytest.raises(Exception):
            s.value = "ETH/USDT"  # type: ignore[misc]

    def test_none_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="must not be None"):
            Symbol(None)  # type: ignore[arg-type]


# ── ExchangeName ────────────────────────────────────────────────


class TestExchangeName:
    """Tests for the ExchangeName value object."""

    @pytest.mark.parametrize("valid", [
        "toobit", "mexc", "bitunix", "lbank", "kcex", "ourbit",
        "binance", "coinbase", "a", "name_with_underscores",
    ])
    def test_valid_names(self, valid: str) -> None:
        assert ExchangeName(valid).value == valid

    @pytest.mark.parametrize("invalid", [
        "", "UpperCase", "has space", "name-with-dashes",
        "name.with.dots", "a" * 33, None,
        "12345",  # starts with digit
    ])
    def test_invalid_names(self, invalid: str | None) -> None:
        with pytest.raises(DomainValidationError):
            ExchangeName(invalid)  # type: ignore[arg-type]

    def test_str(self) -> None:
        assert str(ExchangeName("toobit")) == "toobit"

    def test_repr(self) -> None:
        assert repr(ExchangeName("mexc")) == "ExchangeName(mexc)"

    def test_equality(self) -> None:
        assert ExchangeName("toobit") == ExchangeName("toobit")
        assert ExchangeName("toobit") != ExchangeName("mexc")

    def test_hash(self) -> None:
        assert hash(ExchangeName("a")) == hash(ExchangeName("a"))

    def test_immutable(self) -> None:
        e = ExchangeName("test")
        with pytest.raises(Exception):
            e.value = "other"  # type: ignore[misc]


# ── Timeframe ────────────────────────────────────────────────────


class TestTimeframe:
    """Tests for the Timeframe value object."""

    @pytest.mark.parametrize("valid", ["1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w", "1M", "60m", "120m"])
    def test_valid_timeframes(self, valid: str) -> None:
        assert Timeframe(valid).value == valid

    @pytest.mark.parametrize("invalid", [
        "", "m1", "h1", "abc", " 1m", "1h ", "0m", None,
    ])
    def test_invalid_timeframes(self, invalid: str | None) -> None:
        with pytest.raises(DomainValidationError):
            Timeframe(invalid)  # type: ignore[arg-type]

    def test_class_constants(self) -> None:
        assert Timeframe.M1 == "1m"
        assert Timeframe.M5 == "5m"
        assert Timeframe.H1 == "1h"
        assert Timeframe.D1 == "1d"
        assert Timeframe.W1 == "1w"

    def test_str(self) -> None:
        assert str(Timeframe("1h")) == "1h"

    def test_repr(self) -> None:
        assert repr(Timeframe("5m")) == "Timeframe(5m)"

    def test_equality(self) -> None:
        assert Timeframe("1h") == Timeframe("1h")
        assert Timeframe("1h") != Timeframe("4h")

    def test_immutable(self) -> None:
        t = Timeframe("1m")
        with pytest.raises(Exception):
            t.value = "5m"  # type: ignore[misc]


# ── Price ──────────────────────────────────────────────────────


class TestPrice:
    """Tests for the Price value object."""

    def test_valid_prices(self) -> None:
        assert Price("0").value == Decimal("0")
        assert Price("100.50").value == Decimal("100.50")
        assert Price(Decimal("50000")).value == Decimal("50000")
        assert Price(0).value == Decimal("0")

    def test_negative_price_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Price cannot be negative"):
            Price("-1")

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Invalid decimal"):
            Price("not_a_number")

    def test_str(self) -> None:
        assert "100" in str(Price("100"))

    def test_repr(self) -> None:
        assert repr(Price("100")).startswith("Price(")

    def test_equality(self) -> None:
        assert Price("100") == Price("100")
        assert Price("100") != Price("200")

    def test_immutable(self) -> None:
        p = Price("100")
        with pytest.raises(Exception):
            p.value = Decimal("200")  # type: ignore[misc]


# ── Quantity ────────────────────────────────────────────────────


class TestQuantity:
    """Tests for the Quantity value object."""

    def test_valid_quantities(self) -> None:
        assert Quantity("0").value == Decimal("0")
        assert Quantity("1.5").value == Decimal("1.5")
        assert Quantity(Decimal("0.01")).value == Decimal("0.01")

    def test_negative_quantity_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Quantity cannot be negative"):
            Quantity("-0.1")

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Invalid decimal"):
            Quantity("abc")

    def test_str(self) -> None:
        assert "1.5" in str(Quantity("1.5"))

    def test_repr(self) -> None:
        assert repr(Quantity("1")).startswith("Quantity(")

    def test_equality(self) -> None:
        assert Quantity("1") == Quantity("1")
        assert Quantity("1") != Quantity("2")

    def test_immutable(self) -> None:
        q = Quantity("1")
        with pytest.raises(Exception):
            q.value = Decimal("2")  # type: ignore[misc]


# ── Percentage ──────────────────────────────────────────────────


class TestPercentage:
    """Tests for the Percentage value object."""

    def test_valid_percentages(self) -> None:
        assert Percentage("0").value == Decimal("0")
        assert Percentage("0.05").value == Decimal("0.05")
        assert Percentage("-100").value == Decimal("-100")
        assert Percentage("100").value == Decimal("100")

    def test_out_of_range_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="between -100 and 100"):
            Percentage("101")
        with pytest.raises(DomainValidationError, match="between -100 and 100"):
            Percentage("-101")

    def test_as_percent(self) -> None:
        assert Percentage("0.05").as_percent() == Decimal("5")
        assert Percentage("1").as_percent() == Decimal("100")

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Invalid decimal"):
            Percentage("abc")

    def test_str(self) -> None:
        assert "0.05" in str(Percentage("0.05"))

    def test_repr(self) -> None:
        assert repr(Percentage("0.05")).startswith("Percentage(")

    def test_equality(self) -> None:
        assert Percentage("0.05") == Percentage("0.05")
        assert Percentage("0.05") != Percentage("0.10")

    def test_immutable(self) -> None:
        p = Percentage("0.05")
        with pytest.raises(Exception):
            p.value = Decimal("0.10")  # type: ignore[misc]


# ── Money ──────────────────────────────────────────────────────


class TestMoney:
    """Tests for the Money value object."""

    def test_valid_money(self) -> None:
        m = Money("1000", "USDT")
        assert m.value == Decimal("1000")
        assert m.currency == "USDT"

    def test_default_currency(self) -> None:
        m = Money("500")
        assert m.currency == "USDT"

    def test_negative_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Money value cannot be negative"):
            Money("-100")

    def test_empty_currency_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Currency must not be empty"):
            Money("100", "")

    def test_none_currency_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="must not be None"):
            Money("100", None)  # type: ignore[arg-type]

    def test_str(self) -> None:
        s = str(Money("1000", "USDT"))
        assert "1000" in s
        assert "USDT" in s

    def test_repr(self) -> None:
        assert "Money" in repr(Money("100", "BTC"))

    def test_equality(self) -> None:
        assert Money("100", "USDT") == Money("100", "USDT")
        assert Money("100", "USDT") != Money("200", "USDT")
        assert Money("100", "USDT") != Money("100", "BTC")

    def test_immutable(self) -> None:
        m = Money("100")
        with pytest.raises(Exception):
            m.value = Decimal("200")  # type: ignore[misc]


# ═══════════════════════════════════════════════════════════════
# Canonical Models
# ═══════════════════════════════════════════════════════════════

# ── Ticker ─────────────────────────────────────────────────────


class TestTicker:
    """Tests for the canonical Ticker model."""

    def test_create(self, sample_ticker: Ticker) -> None:
        assert sample_ticker.exchange.value == "toobit"
        assert sample_ticker.symbol.value == "BTC/USDT"
        assert sample_ticker.last_price.value == Decimal("67100")
        assert sample_ticker.bid_price.value == Decimal("67000")
        assert sample_ticker.ask_price.value == Decimal("67200")
        assert sample_ticker.timestamp == TS

    def test_optional_fields(self) -> None:
        t = Ticker(
            exchange=ExchangeName("mexc"),
            symbol=Symbol("ETH/USDT"),
            base_asset="ETH",
            quote_asset="USDT",
            last_price=Price("3500"),
            bid_price=Price("3499"),
            ask_price=Price("3501"),
            mark_price=Price("3500"),
            index_price=Price("3499.5"),
            funding_rate=Decimal("0.0001"),
            open_interest=Decimal("50000"),
        )
        assert t.mark_price is not None
        assert t.mark_price.value == Decimal("3500")
        assert t.funding_rate == Decimal("0.0001")
        assert t.open_interest == Decimal("50000")

    def test_default_timestamp(self) -> None:
        t = Ticker(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price("1"),
            bid_price=Price("1"),
            ask_price=Price("2"),
        )
        assert isinstance(t.timestamp, datetime)

    def test_str(self, sample_ticker: Ticker) -> None:
        s = str(sample_ticker)
        assert "Ticker" in s
        assert "toobit" in s
        assert "BTC/USDT" in s

    def test_equality(self) -> None:
        t1 = Ticker(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price("1"),
            bid_price=Price("1"),
            ask_price=Price("2"),
            timestamp=TS,
        )
        t2 = Ticker(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price("1"),
            bid_price=Price("1"),
            ask_price=Price("2"),
            timestamp=TS,
        )
        assert t1 == t2

    def test_immutable(self, sample_ticker: Ticker) -> None:
        with pytest.raises(Exception):
            sample_ticker.last_price = Price("0")  # type: ignore[misc]

    def test_invalid_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="must be a datetime"):
            Ticker(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                base_asset="BTC",
                quote_asset="USDT",
                last_price=Price("1"),
                bid_price=Price("1"),
                ask_price=Price("2"),
                timestamp="not-a-datetime",  # type: ignore[arg-type]
            )

    def test_none_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            Ticker(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                base_asset="BTC",
                quote_asset="USDT",
                last_price=Price("1"),
                bid_price=Price("1"),
                ask_price=Price("2"),
                timestamp=None,  # type: ignore[arg-type]
            )


# ── OHLCV ──────────────────────────────────────────────────────


class TestOHLCV:
    """Tests for the canonical OHLCV model."""

    def test_create(self, sample_ohlcv: OHLCV) -> None:
        assert sample_ohlcv.exchange.value == "mexc"
        assert sample_ohlcv.symbol.value == "ETH/USDT"
        assert sample_ohlcv.timeframe.value == "5m"
        assert sample_ohlcv.open.value == Decimal("3500")
        assert sample_ohlcv.high.value == Decimal("3510")
        assert sample_ohlcv.low.value == Decimal("3490")
        assert sample_ohlcv.close.value == Decimal("3505")
        assert sample_ohlcv.trades == 0

    def test_default_timestamp(self) -> None:
        c = OHLCV(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            timeframe=Timeframe("1h"),
            open=Price("1"),
            high=Price("2"),
            low=Price("1"),
            close=Price("1.5"),
            volume=Quantity("100"),
        )
        assert isinstance(c.open_time, datetime)
        assert isinstance(c.close_time, datetime)

    def test_negative_trades_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="Trade count cannot be negative"):
            OHLCV(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                timeframe=Timeframe("1h"),
                open=Price("1"),
                high=Price("2"),
                low=Price("1"),
                close=Price("1.5"),
                volume=Quantity("100"),
                trades=-1,
            )

    def test_str(self, sample_ohlcv: OHLCV) -> None:
        s = str(sample_ohlcv)
        assert "OHLCV" in s
        assert "mexc" in s

    def test_equality(self) -> None:
        c1 = OHLCV(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            timeframe=Timeframe("1h"),
            open=Price("1"),
            high=Price("2"),
            low=Price("1"),
            close=Price("1.5"),
            volume=Quantity("100"),
            open_time=TS,
            close_time=TS,
        )
        c2 = OHLCV(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            timeframe=Timeframe("1h"),
            open=Price("1"),
            high=Price("2"),
            low=Price("1"),
            close=Price("1.5"),
            volume=Quantity("100"),
            open_time=TS,
            close_time=TS,
        )
        assert c1 == c2

    def test_immutable(self, sample_ohlcv: OHLCV) -> None:
        with pytest.raises(Exception):
            sample_ohlcv.close = Price("0")  # type: ignore[misc]

    def test_invalid_open_time_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            OHLCV(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                timeframe=Timeframe("1h"),
                open=Price("1"),
                high=Price("2"),
                low=Price("1"),
                close=Price("1.5"),
                volume=Quantity("100"),
                open_time="bad",  # type: ignore[arg-type]
            )

    def test_invalid_close_time_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            OHLCV(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                timeframe=Timeframe("1h"),
                open=Price("1"),
                high=Price("2"),
                low=Price("1"),
                close=Price("1.5"),
                volume=Quantity("100"),
                close_time="bad",  # type: ignore[arg-type]
            )


# ── Trade ──────────────────────────────────────────────────────


class TestTrade:
    """Tests for the canonical Trade model."""

    def test_create(self, sample_trade: Trade) -> None:
        assert sample_trade.trade_id == "tx_001"
        assert sample_trade.side == OrderSide.BUY
        assert sample_trade.price.value == Decimal("67100")
        assert sample_trade.quantity.value == Decimal("0.5")
        assert sample_trade.is_buyer_maker is False

    def test_default_timestamp(self) -> None:
        t = Trade(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            trade_id="t1",
            side=OrderSide.SELL,
            price=Price("1"),
            quantity=Quantity("1"),
        )
        assert isinstance(t.timestamp, datetime)

    def test_empty_trade_id_raises(self) -> None:
        with pytest.raises(DomainValidationError, match="must not be empty"):
            Trade(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                trade_id="",
                side=OrderSide.BUY,
                price=Price("1"),
                quantity=Quantity("1"),
            )

    def test_str(self, sample_trade: Trade) -> None:
        s = str(sample_trade)
        assert "Trade" in s
        assert "bitunix" in s
        assert "BUY" in s

    def test_equality(self) -> None:
        t1 = Trade(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            trade_id="t1",
            side=OrderSide.BUY,
            price=Price("1"),
            quantity=Quantity("1"),
            timestamp=TS,
        )
        t2 = Trade(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            trade_id="t1",
            side=OrderSide.BUY,
            price=Price("1"),
            quantity=Quantity("1"),
            timestamp=TS,
        )
        assert t1 == t2

    def test_immutable(self, sample_trade: Trade) -> None:
        with pytest.raises(Exception):
            sample_trade.trade_id = "other"  # type: ignore[misc]

    def test_invalid_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            Trade(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                trade_id="t1",
                side=OrderSide.BUY,
                price=Price("1"),
                quantity=Quantity("1"),
                timestamp="bad",  # type: ignore[arg-type]
            )


# ── OrderBookLevel ──────────────────────────────────────────────


class TestOrderBookLevel:
    """Tests for OrderBookLevel."""

    def test_create(self) -> None:
        lvl = OrderBookLevel(price=Price("100"), quantity=Quantity("1.5"))
        assert lvl.price.value == Decimal("100")
        assert lvl.quantity.value == Decimal("1.5")

    def test_str(self) -> None:
        assert "Level" in str(OrderBookLevel(price=Price("100"), quantity=Quantity("1")))

    def test_equality(self) -> None:
        l1 = OrderBookLevel(price=Price("100"), quantity=Quantity("1"))
        l2 = OrderBookLevel(price=Price("100"), quantity=Quantity("1"))
        assert l1 == l2
        assert l1 != OrderBookLevel(price=Price("200"), quantity=Quantity("1"))

    def test_immutable(self) -> None:
        lvl = OrderBookLevel(price=Price("100"), quantity=Quantity("1"))
        with pytest.raises(Exception):
            lvl.price = Price("200")  # type: ignore[misc]


# ── OrderBook ──────────────────────────────────────────────────


class TestOrderBook:
    """Tests for the canonical OrderBook model."""

    def test_create(self, sample_order_book: OrderBook) -> None:
        assert sample_order_book.exchange.value == "lbank"
        assert sample_order_book.symbol.value == "BTC/USDT"
        assert len(sample_order_book.bids) == 2
        assert len(sample_order_book.asks) == 1

    def test_best_bid(self, sample_order_book: OrderBook) -> None:
        bb = sample_order_book.best_bid
        assert bb is not None
        assert bb.price.value == Decimal("67000")

    def test_best_ask(self, sample_order_book: OrderBook) -> None:
        ba = sample_order_book.best_ask
        assert ba is not None
        assert ba.price.value == Decimal("67100")

    def test_spread(self, sample_order_book: OrderBook) -> None:
        s = sample_order_book.spread
        assert s is not None
        assert s == Decimal("100")

    def test_mid_price(self, sample_order_book: OrderBook) -> None:
        mp = sample_order_book.mid_price
        assert mp is not None
        assert mp == Decimal("67050")

    def test_empty_book(self) -> None:
        book = OrderBook(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            bids=(),
            asks=(),
            timestamp=TS,
        )
        assert book.best_bid is None
        assert book.best_ask is None
        assert book.spread is None
        assert book.mid_price is None

    def test_default_timestamp(self) -> None:
        book = OrderBook(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            bids=(),
            asks=(),
        )
        assert isinstance(book.timestamp, datetime)

    def test_str(self, sample_order_book: OrderBook) -> None:
        s = str(sample_order_book)
        assert "OrderBook" in s
        assert "lbank" in s

    def test_immutable(self, sample_order_book: OrderBook) -> None:
        with pytest.raises(Exception):
            sample_order_book.bids = ()  # type: ignore[misc]

    def test_invalid_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            OrderBook(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                bids=(),
                asks=(),
                timestamp="bad",  # type: ignore[arg-type]
            )


# ── FundingRate ────────────────────────────────────────────────


class TestFundingRate:
    """Tests for the canonical FundingRate model."""

    def test_create(self, sample_funding_rate: FundingRate) -> None:
        assert sample_funding_rate.exchange.value == "kcex"
        assert sample_funding_rate.symbol.value == "BTC/USDT"
        assert sample_funding_rate.funding_rate == Decimal("0.0001")

    def test_default_timestamp(self) -> None:
        fr = FundingRate(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            funding_rate=Decimal("0.001"),
        )
        assert isinstance(fr.funding_time, datetime)

    def test_str(self, sample_funding_rate: FundingRate) -> None:
        s = str(sample_funding_rate)
        assert "FundingRate" in s
        assert "kcex" in s

    def test_equality(self) -> None:
        fr1 = FundingRate(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            funding_rate=Decimal("0.001"),
            funding_time=TS,
        )
        fr2 = FundingRate(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            funding_rate=Decimal("0.001"),
            funding_time=TS,
        )
        assert fr1 == fr2

    def test_immutable(self, sample_funding_rate: FundingRate) -> None:
        with pytest.raises(Exception):
            sample_funding_rate.funding_rate = Decimal("0")  # type: ignore[misc]

    def test_invalid_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            FundingRate(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                funding_rate=Decimal("0.001"),
                funding_time="bad",  # type: ignore[arg-type]
            )


# ── OpenInterest ──────────────────────────────────────────────


class TestOpenInterest:
    """Tests for the canonical OpenInterest model."""

    def test_create(self, sample_open_interest: OpenInterest) -> None:
        assert sample_open_interest.exchange.value == "ourbit"
        assert sample_open_interest.symbol.value == "BTC/USDT"
        assert sample_open_interest.open_interest.value == Decimal("500.5")

    def test_default_timestamp(self) -> None:
        oi = OpenInterest(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            open_interest=Quantity("100"),
        )
        assert isinstance(oi.timestamp, datetime)

    def test_str(self, sample_open_interest: OpenInterest) -> None:
        s = str(sample_open_interest)
        assert "OpenInterest" in s
        assert "ourbit" in s

    def test_equality(self) -> None:
        oi1 = OpenInterest(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            open_interest=Quantity("100"),
            timestamp=TS,
        )
        oi2 = OpenInterest(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            open_interest=Quantity("100"),
            timestamp=TS,
        )
        assert oi1 == oi2

    def test_immutable(self, sample_open_interest: OpenInterest) -> None:
        with pytest.raises(Exception):
            sample_open_interest.open_interest = Quantity("0")  # type: ignore[misc]

    def test_invalid_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            OpenInterest(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                open_interest=Quantity("100"),
                timestamp="bad",  # type: ignore[arg-type]
            )


# ── Liquidation ────────────────────────────────────────────────


class TestLiquidation:
    """Tests for the canonical Liquidation model."""

    def test_create(self, sample_liquidation: Liquidation) -> None:
        assert sample_liquidation.exchange.value == "toobit"
        assert sample_liquidation.symbol.value == "BTC/USDT"
        assert sample_liquidation.side == OrderSide.SELL
        assert sample_liquidation.price.value == Decimal("65000")
        assert sample_liquidation.quantity.value == Decimal("0.1")

    def test_default_timestamp(self) -> None:
        liq = Liquidation(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            side=OrderSide.BUY,
            price=Price("1"),
            quantity=Quantity("1"),
        )
        assert isinstance(liq.timestamp, datetime)

    def test_str(self, sample_liquidation: Liquidation) -> None:
        s = str(sample_liquidation)
        assert "Liquidation" in s
        assert "toobit" in s
        assert "SELL" in s

    def test_equality(self) -> None:
        l1 = Liquidation(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            side=OrderSide.BUY,
            price=Price("1"),
            quantity=Quantity("1"),
            timestamp=TS,
        )
        l2 = Liquidation(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            side=OrderSide.BUY,
            price=Price("1"),
            quantity=Quantity("1"),
            timestamp=TS,
        )
        assert l1 == l2

    def test_immutable(self, sample_liquidation: Liquidation) -> None:
        with pytest.raises(Exception):
            sample_liquidation.price = Price("0")  # type: ignore[misc]

    def test_invalid_timestamp_raises(self) -> None:
        with pytest.raises(DomainValidationError):
            Liquidation(
                exchange=ExchangeName("a"),
                symbol=Symbol("BTC/USDT"),
                side=OrderSide.BUY,
                price=Price("1"),
                quantity=Quantity("1"),
                timestamp="bad",  # type: ignore[arg-type]
            )


# ═══════════════════════════════════════════════════════════════
# Serialisation / str / repr
# ═══════════════════════════════════════════════════════════════


class TestSerialisation:
    """Tests for string representations of all models."""

    def test_symbol_str(self) -> None:
        assert str(Symbol("BTC/USDT")) == "BTC/USDT"

    def test_exchange_name_str(self) -> None:
        assert str(ExchangeName("toobit")) == "toobit"

    def test_timeframe_str(self) -> None:
        assert str(Timeframe("1h")) == "1h"

    def test_price_str(self) -> None:
        assert "100" in str(Price("100"))

    def test_quantity_str(self) -> None:
        assert "1.5" in str(Quantity("1.5"))

    def test_percentage_str(self) -> None:
        assert "0.05" in str(Percentage("0.05"))

    def test_money_str(self) -> None:
        s = str(Money("100", "BTC"))
        assert "100" in s
        assert "BTC" in s

    def test_ticker_str(self, sample_ticker: Ticker) -> None:
        s = str(sample_ticker)
        assert "Ticker" in s

    def test_ohlcv_str(self, sample_ohlcv: OHLCV) -> None:
        s = str(sample_ohlcv)
        assert "OHLCV" in s

    def test_trade_str(self, sample_trade: Trade) -> None:
        s = str(sample_trade)
        assert "Trade" in s

    def test_order_book_str(self, sample_order_book: OrderBook) -> None:
        s = str(sample_order_book)
        assert "OrderBook" in s

    def test_funding_rate_str(self, sample_funding_rate: FundingRate) -> None:
        s = str(sample_funding_rate)
        assert "FundingRate" in s

    def test_open_interest_str(self, sample_open_interest: OpenInterest) -> None:
        s = str(sample_open_interest)
        assert "OpenInterest" in s

    def test_liquidation_str(self, sample_liquidation: Liquidation) -> None:
        s = str(sample_liquidation)
        assert "Liquidation" in s


# ═══════════════════════════════════════════════════════════════
# Edge Cases
# ═══════════════════════════════════════════════════════════════


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_price_zero(self) -> None:
        p = Price("0")
        assert p.value == Decimal("0")

    def test_quantity_zero(self) -> None:
        q = Quantity("0")
        assert q.value == Decimal("0")

    def test_percentage_boundaries(self) -> None:
        assert Percentage("-100").value == Decimal("-100")
        assert Percentage("100").value == Decimal("100")

    def test_empty_bids_asks(self) -> None:
        book = OrderBook(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            bids=(),
            asks=(),
            timestamp=TS,
        )
        assert book.best_bid is None
        assert book.best_ask is None
        assert book.spread is None
        assert book.mid_price is None

    def test_large_integer_prices(self) -> None:
        p = Price("999999999.99999999")
        assert p.value == Decimal("999999999.99999999")

    def test_ticker_all_optionals(self) -> None:
        """All optional fields can be None."""
        t = Ticker(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            base_asset="BTC",
            quote_asset="USDT",
            last_price=Price("1"),
            bid_price=Price("1"),
            ask_price=Price("2"),
        )
        assert t.mark_price is None
        assert t.index_price is None
        assert t.high_24h is None
        assert t.low_24h is None
        assert t.volume_base is None
        assert t.volume_quote is None
        assert t.price_change_percent is None
        assert t.funding_rate is None
        assert t.open_interest is None

    def test_ohlcv_zero_trades(self) -> None:
        c = OHLCV(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            timeframe=Timeframe("1h"),
            open=Price("1"),
            high=Price("2"),
            low=Price("1"),
            close=Price("1.5"),
            volume=Quantity("100"),
            trades=0,
        )
        assert c.trades == 0

    def test_is_buyer_maker_true(self) -> None:
        t = Trade(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            trade_id="t1",
            side=OrderSide.SELL,
            price=Price("1"),
            quantity=Quantity("1"),
            is_buyer_maker=True,
        )
        assert t.is_buyer_maker is True

    def test_notional(self) -> None:
        t = Trade(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            trade_id="t1",
            side=OrderSide.BUY,
            price=Price("100"),
            quantity=Quantity("0.5"),
            notional=Price("50"),
        )
        assert t.notional is not None
        assert t.notional.value == Decimal("50")

    def test_mark_price_on_funding_rate(self) -> None:
        fr = FundingRate(
            exchange=ExchangeName("a"),
            symbol=Symbol("BTC/USDT"),
            funding_rate=Decimal("0.001"),
            mark_price=Price("50000"),
        )
        assert fr.mark_price is not None
        assert fr.mark_price.value == Decimal("50000")
