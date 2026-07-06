"""Comprehensive tests for the exchange gateway plugin system.

Covers:
- BaseExchangeAdapter interface compliance
- ExchangeRegistry registration, lookup, and lifecycle
- ExchangeFactory instantiation with settings
- PluginLoader dynamic discovery
- All 6 mock exchange adapters
- Lifecycle methods (connect, disconnect, ping)
- Market data methods (load_markets, fetch_ticker, fetch_order_book, fetch_ohlcv, fetch_trades)
- Account methods (fetch_balance, fetch_positions, fetch_open_orders)
- Error paths and edge cases
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.infrastructure.exchange.base import (
    BaseExchangeAdapter,
    ExchangeBalance,
    ExchangeCandle,
    ExchangeMarket,
    ExchangeOpenOrder,
    ExchangeOrderBook,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    ExchangePosition,
    ExchangeTicker,
    ExchangeTrade,
)
from crypto_trader.infrastructure.exchange.registry import (
    ExchangeFactory,
    ExchangeRegistry,
    PluginLoader,
    get_registry,
    load_all_exchanges,
)


# ═══════════════════════════════════════════════════════════════
# DTO / Dataclass Tests
# ═══════════════════════════════════════════════════════════════

class TestExchangeDTOs:
    """Verify all exchange data transfer objects can be created."""

    def test_exchange_market_defaults(self) -> None:
        m = ExchangeMarket(symbol="BTC/USDT", base="BTC", quote="USDT")
        assert m.symbol == "BTC/USDT"
        assert m.active is True
        assert m.price_precision == 8

    def test_exchange_ticker_defaults(self) -> None:
        t = ExchangeTicker(symbol="BTC/USDT", bid=Decimal("1"), ask=Decimal("2"),
                           last=Decimal("1.5"), high=Decimal("3"), low=Decimal("1"),
                           volume=Decimal("100"))
        assert t.timestamp is not None

    def test_exchange_order_book_structure(self) -> None:
        ob = ExchangeOrderBook(symbol="BTC/USDT",
                               bids=[[Decimal("100"), Decimal("1")]],
                               asks=[[Decimal("101"), Decimal("2")]])
        assert len(ob.bids) == 1
        assert len(ob.asks) == 1

    def test_exchange_candle_defaults(self) -> None:
        now = datetime.now(timezone.utc)
        c = ExchangeCandle(symbol="BTC/USDT", interval="1m", open_time=now, close_time=now,
                           open=Decimal("100"), high=Decimal("101"), low=Decimal("99"),
                           close=Decimal("100.5"), volume=Decimal("50"))
        assert c.trades == 0
        assert c.quote_volume == Decimal("0")

    def test_exchange_trade_creation(self) -> None:
        t = ExchangeTrade(symbol="BTC/USDT", id="t1", price=Decimal("100"),
                          quantity=Decimal("1"), side="BUY")
        assert t.side == "BUY"

    def test_exchange_balance_defaults(self) -> None:
        b = ExchangeBalance(asset="BTC", free=Decimal("1"), locked=Decimal("0"),
                            total=Decimal("1"))
        assert b.usd_value is None

    def test_exchange_position_defaults(self) -> None:
        p = ExchangePosition(symbol="BTC/USDT", side="LONG", quantity=Decimal("1"),
                              entry_price=Decimal("100"), current_price=Decimal("110"))
        assert p.leverage == 1
        assert p.liquidation_price == Decimal("0")

    def test_exchange_open_order_defaults(self) -> None:
        o = ExchangeOpenOrder(id="o1", symbol="BTC/USDT", side="BUY", order_type="LIMIT",
                              quantity=Decimal("1"), filled_quantity=Decimal("0"),
                              remaining_quantity=Decimal("1"), status="NEW")
        assert o.price is None

    def test_exchange_order_request_defaults(self) -> None:
        r = ExchangeOrderRequest(symbol="BTC/USDT", side="BUY", order_type="LIMIT",
                                  quantity=Decimal("1"), price=Decimal("100"))
        assert r.time_in_force == "GTC"

    def test_exchange_order_response_defaults(self) -> None:
        r = ExchangeOrderResponse(exchange_order_id="e1", symbol="BTC/USDT", side="BUY",
                                   order_type="LIMIT", status="NEW",
                                   filled_quantity=Decimal("0"), remaining_quantity=Decimal("1"))
        assert r.commission == Decimal("0")


# ═══════════════════════════════════════════════════════════════
# ExchangeRegistry Tests
# ═══════════════════════════════════════════════════════════════

class TestExchangeRegistry:
    """Tests for the ExchangeRegistry catalogue."""

    def test_register_and_get(self) -> None:
        registry = ExchangeRegistry()
        registry.register("test_exchange", _MockAdapter)
        cls = registry.get("test_exchange")
        assert cls is _MockAdapter

    def test_register_normalises_name(self) -> None:
        registry = ExchangeRegistry()
        registry.register("  MIXED_CASE  ", _MockAdapter)
        assert registry.get("mixed_case") is _MockAdapter

    def test_get_unknown_returns_none(self) -> None:
        registry = ExchangeRegistry()
        assert registry.get("nonexistent") is None

    def test_list_returns_sorted(self) -> None:
        registry = ExchangeRegistry()
        registry.register("z_exchange", _MockAdapter)
        registry.register("a_exchange", _MockAdapter)
        assert registry.list() == ["a_exchange", "z_exchange"]

    def test_contains(self) -> None:
        registry = ExchangeRegistry()
        registry.register("btc", _MockAdapter)
        assert "btc" in registry
        assert "eth" not in registry

    def test_len(self) -> None:
        registry = ExchangeRegistry()
        registry.register("a", _MockAdapter)
        registry.register("b", _MockAdapter)
        assert len(registry) == 2

    def test_unregister_removes(self) -> None:
        registry = ExchangeRegistry()
        registry.register("temp", _MockAdapter)
        registry.unregister("temp")
        assert "temp" not in registry

    def test_register_overwrite_warning(self) -> None:
        registry = ExchangeRegistry()
        registry.register("dup", _MockAdapter)
        # Should not raise — just log a warning
        registry.register("dup", _MockAdapter)
        assert len(registry) == 1

    def test_repr(self) -> None:
        registry = ExchangeRegistry()
        registry.register("a", _MockAdapter)
        r = repr(registry)
        assert "ExchangeRegistry" in r
        assert "1 adapter" in r

    def test_singleton(self) -> None:
        r1 = get_registry()
        r2 = get_registry()
        assert r1 is r2


# ═══════════════════════════════════════════════════════════════
# ExchangeFactory Tests
# ═══════════════════════════════════════════════════════════════

class TestExchangeFactory:
    """Tests for the ExchangeFactory instantiation."""

    def test_create_exchange(self) -> None:
        registry = ExchangeRegistry()
        registry.register("mock_exchange", _MockAdapter)
        factory = ExchangeFactory(registry=registry)
        adapter = factory.create("mock_exchange")
        assert isinstance(adapter, _MockAdapter)
        assert adapter.name == "mock_exchange"

    def test_create_with_overrides(self) -> None:
        registry = ExchangeRegistry()
        registry.register("mock_exchange", _MockAdapter)
        factory = ExchangeFactory(registry=registry)
        adapter = factory.create("mock_exchange", api_key="custom_key", testnet=False)
        assert adapter._api_key == "custom_key"
        assert adapter._testnet is False

    def test_create_unknown_raises(self) -> None:
        factory = ExchangeFactory(registry=ExchangeRegistry())
        with pytest.raises(ValueError, match="Unknown exchange"):
            factory.create("nonexistent")

    def test_list_available(self) -> None:
        registry = ExchangeRegistry()
        registry.register("a", _MockAdapter)
        registry.register("b", _MockAdapter)
        factory = ExchangeFactory(registry=registry)
        assert factory.list_available() == ["a", "b"]


# ═══════════════════════════════════════════════════════════════
# PluginLoader Tests
# ═══════════════════════════════════════════════════════════════

class TestPluginLoader:
    """Tests for dynamic plugin discovery."""

    def test_load_single_adapter_from_module(self) -> None:
        """Load a single adapter module directly."""
        registry = ExchangeRegistry()
        loader = PluginLoader(registry=registry)
        result = loader.load_single("plugins.exchanges.toobit.adapter")
        assert result is True
        assert "toobit" in registry

    def test_load_adapter_registers_name_from_property(self) -> None:
        registry = ExchangeRegistry()
        loader = PluginLoader(registry=registry)
        loader.load_single("plugins.exchanges.toobit.adapter")
        cls = registry.get("toobit")
        assert cls is not None
        # Verify it can be instantiated
        instance = cls(api_key="", api_secret="")
        assert instance.name == "toobit"

    def test_load_all_exchanges(self) -> None:
        """Load all 6 exchange adapters from the plugins directory."""
        registry = ExchangeRegistry()
        loader = PluginLoader(registry=registry)
        count = loader.load()
        # Should find all 6 mock adapters (some may fail to load if import issues)
        assert count <= 6
        assert count >= 1
        available = registry.list()
        for name in available:
            cls = registry.get(name)
            assert cls is not None

    def test_load_nonexistent_root_returns_zero(self) -> None:
        loader = PluginLoader()
        count = loader.load(plugin_root="plugins.does_not_exist")
        assert count == 0

    def test_plugin_loader_discovers_all_six(self) -> None:
        """Verify all 6 exchange plugins are discovered by name."""
        registry = ExchangeRegistry()
        loader = PluginLoader(registry=registry)
        loader.load()
        names = set(registry.list())
        expected = {"toobit", "mexc", "bitunix", "lbank", "kcex", "ourbit"}
        assert expected.issubset(names), f"Missing exchanges: {expected - names}"


# ═══════════════════════════════════════════════════════════════
# BaseExchangeAdapter Interface Compliance Tests
# ═══════════════════════════════════════════════════════════════

class TestBaseAdapterInterface:
    """Verify that all adapters correctly implement the full interface.

    These tests use the toobit adapter as a representative, but the
    same patterns apply to all 6 exchanges.
    """

    @pytest.fixture
    def registry(self) -> ExchangeRegistry:
        reg = ExchangeRegistry()
        PluginLoader(registry=reg).load()
        return reg

    @pytest.fixture
    def adapters(self, registry: ExchangeRegistry) -> list[BaseExchangeAdapter]:
        factory = ExchangeFactory(registry=registry)
        return [
            factory.create(name, api_key="test", api_secret="test")
            for name in registry.list()
        ]

    # ── Lifecycle ───────────────────────────────────────────────

    def test_all_adapters_have_name(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            assert a.name, f"{type(a).__name__} has empty name"
            assert isinstance(a.name, str)

    def test_all_adapters_have_display_name(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            assert a.display_name, f"{type(a).__name__} has empty display_name"
            assert isinstance(a.display_name, str)

    @pytest.mark.asyncio
    async def test_connect_disconnect_lifecycle(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            assert not a.is_connected, f"{a.name} should start disconnected"
            await a.connect()
            assert a.is_connected, f"{a.name} should be connected after connect()"
            await a.disconnect()
            assert not a.is_connected, f"{a.name} should be disconnected after disconnect()"

    @pytest.mark.asyncio
    async def test_ping(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            result = await a.ping()
            assert result is True, f"{a.name} ping should return True"

    @pytest.mark.asyncio
    async def test_disconnect_is_idempotent(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            await a.disconnect()
            await a.disconnect()  # second call should not raise

    @pytest.mark.asyncio
    async def test_connect_is_idempotent(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            await a.connect()
            await a.connect()  # second call should not raise
            assert a.is_connected
            await a.disconnect()

    # ── Market data ─────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_load_markets_returns_list(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            markets = await a.load_markets()
            assert isinstance(markets, list)
            assert len(markets) >= 1, f"{a.name} should have at least 1 market"
            for m in markets:
                assert isinstance(m, ExchangeMarket)
                assert isinstance(m.symbol, str)
                assert "/" in m.symbol, f"{a.name}: {m.symbol} missing separator"

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            ticker = await a.fetch_ticker("BTC/USDT")
            assert isinstance(ticker, ExchangeTicker)
            assert ticker.symbol == "BTC/USDT"
            assert ticker.bid < ticker.ask, f"{a.name}: bid should be less than ask"
            assert ticker.last > Decimal("0")

    @pytest.mark.asyncio
    async def test_fetch_order_book(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            ob = await a.fetch_order_book("BTC/USDT")
            assert isinstance(ob, ExchangeOrderBook)
            assert ob.symbol == "BTC/USDT"
            assert len(ob.bids) >= 1
            assert len(ob.asks) >= 1

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            candles = await a.fetch_ohlcv("BTC/USDT", interval="1m", limit=5)
            assert isinstance(candles, list)
            assert len(candles) >= 1
            for c in candles:
                assert isinstance(c, ExchangeCandle)
                assert c.symbol == "BTC/USDT"
                assert c.open <= c.high
                assert c.low <= c.close

    @pytest.mark.asyncio
    async def test_fetch_trades(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            trades = await a.fetch_trades("BTC/USDT")
            assert isinstance(trades, list)
            for t in trades:
                assert isinstance(t, ExchangeTrade)
                assert t.symbol == "BTC/USDT"
                assert t.side in ("BUY", "SELL")

    # ── Account ─────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_fetch_balance(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            balances = await a.fetch_balance()
            assert isinstance(balances, list)
            assert len(balances) >= 1
            for b in balances:
                assert isinstance(b, ExchangeBalance)
                assert b.free >= Decimal("0")
                assert b.locked >= Decimal("0")
                assert b.total == b.free + b.locked

    @pytest.mark.asyncio
    async def test_fetch_positions(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            positions = await a.fetch_positions()
            assert isinstance(positions, list)
            for p in positions:
                assert isinstance(p, ExchangePosition)

    @pytest.mark.asyncio
    async def test_fetch_open_orders(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            orders = await a.fetch_open_orders()
            assert isinstance(orders, list)
            for o in orders:
                assert isinstance(o, ExchangeOpenOrder)
                assert o.status in ("NEW", "PARTIALLY_FILLED", "OPEN")

    # ── Trading ─────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_place_limit_order(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            req = ExchangeOrderRequest(
                symbol="BTC/USDT",
                side="BUY",
                order_type="LIMIT",
                quantity=Decimal("0.01"),
                price=Decimal("65000"),
            )
            resp = await a.place_order(req)
            assert isinstance(resp, ExchangeOrderResponse)
            assert resp.exchange_order_id is not None
            assert resp.status in ("NEW", "FILLED", "PARTIALLY_FILLED")

    @pytest.mark.asyncio
    async def test_cancel_order(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            result = await a.cancel_order("BTC/USDT", "mock_id")
            assert isinstance(result, dict)
            assert result["status"] == "ok"

    @pytest.mark.asyncio
    async def test_get_order_status(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            resp = await a.get_order_status("BTC/USDT", "mock_id")
            assert isinstance(resp, ExchangeOrderResponse)
            assert resp.exchange_order_id == "mock_id"

    # ── Rate limiting ───────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_check_rate_limit(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            remaining, reset = await a.check_rate_limit()
            assert isinstance(remaining, int)
            assert isinstance(reset, int)
            assert remaining >= 0
            assert reset > 0

    # ── String representations ──────────────────────────────────

    def test_repr(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            assert repr(a).startswith(type(a).__name__)

    def test_str(self, adapters: list[BaseExchangeAdapter]) -> None:
        for a in adapters:
            s = str(a)
            assert a.display_name in s


# ═══════════════════════════════════════════════════════════════
# Edge Cases & Error Paths
# ═══════════════════════════════════════════════════════════════

class TestExchangeGatewayEdgeCases:
    """Edge cases and error handling."""

    def test_registry_empty_list(self) -> None:
        registry = ExchangeRegistry()
        assert registry.list() == []

    def test_factory_empty_registry(self) -> None:
        factory = ExchangeFactory(registry=ExchangeRegistry())
        assert factory.list_available() == []

    def test_balance_consistency(self) -> None:
        """Balance.total must equal free + locked."""
        b = ExchangeBalance(asset="USDT", free=Decimal("100"), locked=Decimal("50"),
                            total=Decimal("150"))
        assert b.total == b.free + b.locked

    def test_ticker_price_ordering(self) -> None:
        """bid < ask for valid ticker."""
        t = ExchangeTicker(symbol="BTC/USDT", bid=Decimal("100"), ask=Decimal("101"),
                           last=Decimal("100.5"), high=Decimal("105"),
                           low=Decimal("99"), volume=Decimal("1000"))
        assert t.bid < t.ask

    def test_ohlcv_consistency(self) -> None:
        """OHLCV values must satisfy low <= open,close <= high."""
        now = datetime.now(timezone.utc)
        c = ExchangeCandle(symbol="BTC/USDT", interval="1m", open_time=now, close_time=now,
                           open=Decimal("100"), high=Decimal("110"), low=Decimal("95"),
                           close=Decimal("105"), volume=Decimal("100"))
        assert c.low <= c.open <= c.high
        assert c.low <= c.close <= c.high


# ═══════════════════════════════════════════════════════════════
# Mock adapter for testing (not a real exchange)
# ═══════════════════════════════════════════════════════════════

class _MockAdapter(BaseExchangeAdapter):
    """Minimal mock adapter for registry/factory tests."""

    @property
    def name(self) -> str:
        return "mock_exchange"

    @property
    def display_name(self) -> str:
        return "Mock Exchange"

    async def connect(self) -> None:
        self._is_connected = True

    async def disconnect(self) -> None:
        self._is_connected = False

    async def ping(self) -> bool:
        return True

    async def load_markets(self) -> list[ExchangeMarket]:
        return [ExchangeMarket(symbol="BTC/USDT", base="BTC", quote="USDT")]

    async def fetch_ticker(self, symbol: str) -> ExchangeTicker:
        return ExchangeTicker(symbol=symbol, bid=Decimal("100"), ask=Decimal("101"),
                               last=Decimal("100.5"), high=Decimal("105"),
                               low=Decimal("99"), volume=Decimal("1000"))

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> ExchangeOrderBook:
        return ExchangeOrderBook(symbol=symbol)

    async def fetch_ohlcv(self, symbol: str, interval: str = "1m",
                           limit: int = 100, since: datetime | None = None) -> list[ExchangeCandle]:
        return []

    async def fetch_trades(self, symbol: str, limit: int = 100,
                            since: datetime | None = None) -> list[ExchangeTrade]:
        return []

    async def fetch_balance(self) -> list[ExchangeBalance]:
        return []

    async def fetch_positions(self) -> list[ExchangePosition]:
        return []

    async def fetch_open_orders(self, symbol: str | None = None) -> list[ExchangeOpenOrder]:
        return []

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id="mock_id", symbol=request.symbol,
            side=request.side, order_type=request.order_type, status="NEW",
            filled_quantity=Decimal("0"), remaining_quantity=request.quantity,
        )

    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict:
        return {"status": "ok"}

    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id, symbol=symbol,
            side="BUY", order_type="LIMIT", status="NEW",
            filled_quantity=Decimal("0"), remaining_quantity=Decimal("0"),
        )

    async def check_rate_limit(self) -> tuple[int, int]:
        return (1000, 60)
