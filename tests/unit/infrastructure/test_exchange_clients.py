"""Exhaustive tests for the exchange client layer.

Target: >95% coverage of ``infrastructure/exchange/clients/``.

Test categories:
- Error types
- Config construction
- ClientRegistry and ExchangeClientFactory
- BaseExchangeClient HTTP infrastructure (retry, backoff, rate limiting, error mapping)
- All 6 exchange clients (happy path via mocked HTTP)
- Error paths (timeouts, network errors, HTTP errors, malformed JSON)
- Edge cases (empty payloads, 429 retry-after, 5xx with retry)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient
from crypto_trader.infrastructure.exchange.clients.bitunix import BitunixClient
from crypto_trader.infrastructure.exchange.clients.config import ExchangeClientConfig
from crypto_trader.infrastructure.exchange.clients.errors import (
    AuthenticationError,
    ExchangeClientError,
    ExchangeError,
    ExchangeUnavailableError,
    InvalidResponseError,
    NetworkError,
    RateLimitError,
    TimeoutError,
)
from crypto_trader.infrastructure.exchange.clients.kcex import KcexClient
from crypto_trader.infrastructure.exchange.clients.lbank import LbankClient
from crypto_trader.infrastructure.exchange.clients.mexc import MexcClient
from crypto_trader.infrastructure.exchange.clients.ourbit import OurbitClient
from crypto_trader.infrastructure.exchange.clients.registry import (
    ClientRegistry,
    ExchangeClientFactory,
    get_client_registry,
)
from crypto_trader.infrastructure.exchange.clients.toobit import ToobitClient
from tests.fixtures.exchanges.payloads import (
    ERROR_401,
    ERROR_403,
    ERROR_429,
    ERROR_500,
    PING_OK,
    SERVER_TIME_OK,
    depth_payload,
    exchange_info_payload,
    funding_rate_payload,
    klines_payload,
    open_interest_payload,
    ticker_payload,
    trades_payload,
)


# ═══════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════


def _make_response(data: object, status: int = 200) -> httpx.Response:
    """Build a mock ``httpx.Response``."""
    content = json.dumps(data).encode() if isinstance(data, (dict, list)) else str(data).encode()
    return httpx.Response(status_code=status, content=content)


@pytest.fixture
def config() -> ExchangeClientConfig:
    return ExchangeClientConfig.for_exchange("toobit", api_key="test_key", api_secret="test_secret")


@pytest.fixture
def client(config: ExchangeClientConfig) -> ToobitClient:
    return ToobitClient(config)


# ═══════════════════════════════════════════════════════════════
# Error types
# ═══════════════════════════════════════════════════════════════


class TestErrors:
    """Tests for the exchange client error hierarchy."""

    def test_base_error(self) -> None:
        err = ExchangeClientError("test", exchange="toobit")
        assert str(err) == "test"
        assert err.exchange == "toobit"

    def test_rate_limit_error_with_retry_after(self) -> None:
        err = RateLimitError("rate limited", exchange="mexc", retry_after=30.0)
        assert err.retry_after == 30.0

    def test_rate_limit_error_no_retry_after(self) -> None:
        err = RateLimitError("rate limited", exchange="mexc")
        assert err.retry_after is None

    def test_error_subclass_hierarchy(self) -> None:
        assert issubclass(ExchangeError, ExchangeClientError)
        assert issubclass(NetworkError, ExchangeClientError)
        assert issubclass(TimeoutError, ExchangeClientError)
        assert issubclass(RateLimitError, ExchangeClientError)
        assert issubclass(AuthenticationError, ExchangeClientError)
        assert issubclass(ExchangeUnavailableError, ExchangeClientError)
        assert issubclass(InvalidResponseError, ExchangeClientError)


# ═══════════════════════════════════════════════════════════════
# ExchangeClientConfig
# ═══════════════════════════════════════════════════════════════


class TestExchangeClientConfig:
    """Tests for the client configuration."""

    def test_for_exchange_toobit(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("toobit")
        assert cfg.exchange_name == "toobit"
        assert cfg.base_url == "https://api.toobit.com"

    def test_for_exchange_mexc(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("mexc")
        assert cfg.exchange_name == "mexc"

    def test_for_exchange_bitunix(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("bitunix")
        assert cfg.exchange_name == "bitunix"

    def test_for_exchange_lbank(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("lbank")
        assert cfg.exchange_name == "lbank"

    def test_for_exchange_kcex(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("kcex")
        assert cfg.exchange_name == "kcex"

    def test_for_exchange_ourbit(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("ourbit")
        assert cfg.exchange_name == "ourbit"

    def test_for_exchange_with_overrides(self) -> None:
        cfg = ExchangeClientConfig.for_exchange(
            "toobit", api_key="custom_key", timeout=60.0, testnet=False
        )
        assert cfg.api_key == "custom_key"
        assert cfg.timeout == 60.0
        assert cfg.testnet is False

    def test_defaults(self) -> None:
        cfg = ExchangeClientConfig()
        assert cfg.timeout == 30.0
        assert cfg.retry_count == 3
        assert cfg.retry_backoff_base == 1.0
        assert cfg.user_agent == "AI-Crypto-Trader/0.1.0"

    def test_frozen(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("toobit")
        with pytest.raises(Exception):
            cfg.timeout = 60  # type: ignore[misc]


# ═══════════════════════════════════════════════════════════════
# ClientRegistry
# ═══════════════════════════════════════════════════════════════


class TestClientRegistry:
    """Tests for the client registry."""

    def test_register_and_get(self) -> None:
        reg = ClientRegistry()
        reg.register("test_exchange", ToobitClient)
        assert reg.get("test_exchange") is ToobitClient

    def test_get_unknown_returns_none(self) -> None:
        reg = ClientRegistry()
        assert reg.get("nonexistent") is None

    def test_list_returns_sorted(self) -> None:
        reg = ClientRegistry()
        reg.register("z", ToobitClient)
        reg.register("a", ToobitClient)
        assert reg.list() == ["a", "z"]

    def test_contains(self) -> None:
        reg = ClientRegistry()
        reg.register("toobit", ToobitClient)
        assert "toobit" in reg
        assert "nonexistent" not in reg

    def test_len(self) -> None:
        reg = ClientRegistry()
        reg.register("a", ToobitClient)
        reg.register("b", ToobitClient)
        assert len(reg) == 2

    def test_singleton_has_all_exchanges(self) -> None:
        reg = get_client_registry()
        assert "toobit" in reg
        assert "mexc" in reg
        assert "bitunix" in reg
        assert "lbank" in reg
        assert "kcex" in reg
        assert "ourbit" in reg


# ═══════════════════════════════════════════════════════════════
# ExchangeClientFactory
# ═══════════════════════════════════════════════════════════════


class TestExchangeClientFactory:
    """Tests for the client factory."""

    def test_create(self) -> None:
        factory = ExchangeClientFactory(registry=get_client_registry())
        client = factory.create("toobit")
        assert isinstance(client, ToobitClient)
        assert client.config.api_key == ""
        assert client.config.testnet is True

    def test_create_with_overrides(self) -> None:
        factory = ExchangeClientFactory(registry=get_client_registry())
        client = factory.create("toobit", api_key="custom", testnet=False)
        assert client.config.api_key == "custom"
        assert client.config.testnet is False

    def test_create_unknown_raises(self) -> None:
        factory = ExchangeClientFactory(registry=ClientRegistry())
        with pytest.raises(ValueError, match="Unknown exchange client"):
            factory.create("nonexistent")

    def test_list_available(self) -> None:
        reg = ClientRegistry()
        reg.register("a", ToobitClient)
        reg.register("b", ToobitClient)
        factory = ExchangeClientFactory(registry=reg)
        assert factory.list_available() == ["a", "b"]


# ═══════════════════════════════════════════════════════════════
# BaseExchangeClient — HTTP infrastructure
# ═══════════════════════════════════════════════════════════════


class TestBaseExchangeClientHttp:
    """Tests for the HTTP infrastructure (retry, error mapping, etc.)."""

    @pytest.mark.asyncio
    async def test_successful_request(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response({"key": "value"}))
            mock_ensure.return_value = mock_http
            result = await client._request("GET", "/test")
            assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_timeout_triggers_retry_then_raises(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
            mock_ensure.return_value = mock_http
            with pytest.raises(TimeoutError, match="Timeout"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_timeout_retries_then_succeeds(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(
                side_effect=[
                    httpx.TimeoutException("timeout"),
                    _make_response({"ok": True}),
                ]
            )
            mock_ensure.return_value = mock_http
            result = await client._request("GET", "/test")
            assert result == {"ok": True}

    @pytest.mark.asyncio
    async def test_network_error_triggers_retry_then_raises(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(side_effect=httpx.NetworkError("connection refused"))
            mock_ensure.return_value = mock_http
            with pytest.raises(NetworkError, match="NetworkError"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_429_raises_rate_limit_error(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            resp = _make_response(ERROR_429, status=429)
            resp.headers["Retry-After"] = "30"
            mock_http.request = AsyncMock(return_value=resp)
            mock_ensure.return_value = mock_http
            with pytest.raises(RateLimitError) as exc_info:
                await client._request("GET", "/test")
            assert exc_info.value.retry_after == 30.0

    @pytest.mark.asyncio
    async def test_429_no_retry_after(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response(ERROR_429, status=429))
            mock_ensure.return_value = mock_http
            with pytest.raises(RateLimitError) as exc_info:
                await client._request("GET", "/test")
            assert exc_info.value.retry_after is None

    @pytest.mark.asyncio
    async def test_401_raises_authentication_error(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response(ERROR_401, status=401))
            mock_ensure.return_value = mock_http
            with pytest.raises(AuthenticationError, match="Authentication failed"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_403_raises_authentication_error(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response(ERROR_403, status=403))
            mock_ensure.return_value = mock_http
            with pytest.raises(AuthenticationError, match="Authentication failed"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_500_retries_then_raises(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response(ERROR_500, status=500))
            mock_ensure.return_value = mock_http
            with pytest.raises(ExchangeUnavailableError, match="500"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_500_retries_then_succeeds(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(
                side_effect=[
                    _make_response(ERROR_500, status=500),
                    _make_response({"ok": True}),
                ]
            )
            mock_ensure.return_value = mock_http
            result = await client._request("GET", "/test")
            assert result == {"ok": True}

    @pytest.mark.asyncio
    async def test_400_other_raises_exchange_error(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response({"code": -1000}, status=400))
            mock_ensure.return_value = mock_http
            with pytest.raises(ExchangeError, match="400"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_malformed_json_raises_invalid_response(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            resp = httpx.Response(
                status_code=200,
                content=b"{bad json",
            )
            mock_http.request = AsyncMock(return_value=resp)
            mock_ensure.return_value = mock_http
            with pytest.raises(InvalidResponseError, match="Invalid JSON"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_retry_exhausted_raises_exchange_error(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(
                side_effect=httpx.NetworkError("persistent failure")
            )
            mock_ensure.return_value = mock_http
            with pytest.raises(ExchangeClientError):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_async_context_manager(self, config: ExchangeClientConfig) -> None:
        async with ToobitClient(config) as c:
            assert isinstance(c, ToobitClient)

    @pytest.mark.asyncio
    async def test_close_idempotent(self, client: ToobitClient) -> None:
        await client.close()
        await client.close()  # second call should not raise


# ═══════════════════════════════════════════════════════════════
# Per-exchange client tests (happy path with mocked HTTP)
# ═══════════════════════════════════════════════════════════════


class _ClientTestMixin:
    """Mixin providing helper to patch HTTP for a client."""

    @staticmethod
    def _mock_response(client: BaseExchangeClient, response: object, status: int = 200) -> AsyncMock:
        mock_http = AsyncMock()
        mock_http.request = AsyncMock(return_value=_make_response(response, status))
        patcher = patch.object(client, "_ensure_client", return_value=mock_http)
        patcher.start()
        return mock_http

    @staticmethod
    def _cleanup(client: BaseExchangeClient) -> None:
        patcher = patch.object(client, "_ensure_client")
        patcher.stop()


class TestToobitClient(_ClientTestMixin):
    """Tests for the Toobit client."""

    @pytest.fixture
    def client(self) -> ToobitClient:
        cfg = ExchangeClientConfig.for_exchange("toobit", api_key="k", api_secret="s")
        return ToobitClient(cfg)

    @pytest.mark.asyncio
    async def test_ping(self, client: ToobitClient) -> None:
        self._mock_response(client, PING_OK)
        result = await client.ping()
        assert result == {}

    @pytest.mark.asyncio
    async def test_server_time(self, client: ToobitClient) -> None:
        self._mock_response(client, SERVER_TIME_OK)
        result = await client.server_time()
        assert result["serverTime"] == 1620990789123

    @pytest.mark.asyncio
    async def test_load_markets(self, client: ToobitClient) -> None:
        self._mock_response(client, exchange_info_payload())
        result = await client.load_markets()
        assert len(result) == 2
        assert result[0]["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, client: ToobitClient) -> None:
        self._mock_response(client, ticker_payload())
        result = await client.fetch_ticker("BTCUSDT")
        assert result["symbol"] == "BTCUSDT"
        assert result["bidPrice"] == "67200.00"

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, client: ToobitClient) -> None:
        self._mock_response(client, klines_payload(3))
        result = await client.fetch_ohlcv("BTCUSDT", interval="1m", limit=3)
        assert len(result) == 3

    @pytest.mark.asyncio
    async def test_fetch_orderbook(self, client: ToobitClient) -> None:
        self._mock_response(client, depth_payload())
        result = await client.fetch_orderbook("BTCUSDT")
        assert "bids" in result
        assert "asks" in result

    @pytest.mark.asyncio
    async def test_fetch_recent_trades(self, client: ToobitClient) -> None:
        self._mock_response(client, trades_payload())
        result = await client.fetch_recent_trades("BTCUSDT")
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_fetch_funding_rate(self, client: ToobitClient) -> None:
        self._mock_response(client, funding_rate_payload())
        result = await client.fetch_funding_rate("BTCUSDT")
        assert result["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_open_interest(self, client: ToobitClient) -> None:
        self._mock_response(client, open_interest_payload())
        result = await client.fetch_open_interest("BTCUSDT")
        assert result["symbol"] == "BTCUSDT"


class TestMexcClient(_ClientTestMixin):
    """Tests for the MEXC client."""

    @pytest.fixture
    def client(self) -> MexcClient:
        cfg = ExchangeClientConfig.for_exchange("mexc", api_key="k", api_secret="s")
        return MexcClient(cfg)

    @pytest.mark.asyncio
    async def test_ping(self, client: MexcClient) -> None:
        self._mock_response(client, PING_OK)
        assert await client.ping() == {}

    @pytest.mark.asyncio
    async def test_server_time(self, client: MexcClient) -> None:
        self._mock_response(client, SERVER_TIME_OK)
        assert (await client.server_time())["serverTime"] == 1620990789123

    @pytest.mark.asyncio
    async def test_load_markets(self, client: MexcClient) -> None:
        self._mock_response(client, exchange_info_payload())
        result = await client.load_markets()
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, client: MexcClient) -> None:
        self._mock_response(client, ticker_payload())
        result = await client.fetch_ticker("BTCUSDT")
        assert result["bidPrice"] == "67200.00"

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, client: MexcClient) -> None:
        self._mock_response(client, klines_payload(3))
        assert len(await client.fetch_ohlcv("BTCUSDT", limit=3)) == 3

    @pytest.mark.asyncio
    async def test_fetch_orderbook(self, client: MexcClient) -> None:
        self._mock_response(client, depth_payload())
        result = await client.fetch_orderbook("BTCUSDT")
        assert "bids" in result

    @pytest.mark.asyncio
    async def test_fetch_recent_trades(self, client: MexcClient) -> None:
        self._mock_response(client, trades_payload())
        assert len(await client.fetch_recent_trades("BTCUSDT")) == 2

    @pytest.mark.asyncio
    async def test_fetch_funding_rate(self, client: MexcClient) -> None:
        self._mock_response(client, funding_rate_payload())
        assert (await client.fetch_funding_rate("BTCUSDT"))["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_open_interest(self, client: MexcClient) -> None:
        self._mock_response(client, open_interest_payload())
        assert (await client.fetch_open_interest("BTCUSDT"))["symbol"] == "BTCUSDT"


class TestBitunixClient(_ClientTestMixin):
    """Tests for the Bitunix client."""

    @pytest.fixture
    def client(self) -> BitunixClient:
        cfg = ExchangeClientConfig.for_exchange("bitunix", api_key="k", api_secret="s")
        return BitunixClient(cfg)

    @pytest.mark.asyncio
    async def test_ping(self, client: BitunixClient) -> None:
        self._mock_response(client, PING_OK)
        assert await client.ping() == {}

    @pytest.mark.asyncio
    async def test_server_time(self, client: BitunixClient) -> None:
        self._mock_response(client, SERVER_TIME_OK)
        assert (await client.server_time())["serverTime"] == 1620990789123

    @pytest.mark.asyncio
    async def test_load_markets(self, client: BitunixClient) -> None:
        self._mock_response(client, exchange_info_payload())
        assert len(await client.load_markets()) == 2

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, client: BitunixClient) -> None:
        self._mock_response(client, ticker_payload())
        result = await client.fetch_ticker("BTCUSDT")
        assert result["bidPrice"] == "67200.00"

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, client: BitunixClient) -> None:
        self._mock_response(client, klines_payload(3))
        assert len(await client.fetch_ohlcv("BTCUSDT", limit=3)) == 3

    @pytest.mark.asyncio
    async def test_fetch_orderbook(self, client: BitunixClient) -> None:
        self._mock_response(client, depth_payload())
        assert "bids" in await client.fetch_orderbook("BTCUSDT")

    @pytest.mark.asyncio
    async def test_fetch_recent_trades(self, client: BitunixClient) -> None:
        self._mock_response(client, trades_payload())
        assert len(await client.fetch_recent_trades("BTCUSDT")) == 2

    @pytest.mark.asyncio
    async def test_fetch_funding_rate(self, client: BitunixClient) -> None:
        self._mock_response(client, funding_rate_payload())
        assert (await client.fetch_funding_rate("BTCUSDT"))["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_open_interest(self, client: BitunixClient) -> None:
        self._mock_response(client, open_interest_payload())
        assert (await client.fetch_open_interest("BTCUSDT"))["symbol"] == "BTCUSDT"


class TestLbankClient(_ClientTestMixin):
    """Tests for the LBank client."""

    @pytest.fixture
    def client(self) -> LbankClient:
        cfg = ExchangeClientConfig.for_exchange("lbank", api_key="k", api_secret="s")
        return LbankClient(cfg)

    @pytest.mark.asyncio
    async def test_ping(self, client: LbankClient) -> None:
        self._mock_response(client, PING_OK)
        assert await client.ping() == {}

    @pytest.mark.asyncio
    async def test_server_time(self, client: LbankClient) -> None:
        self._mock_response(client, SERVER_TIME_OK)
        assert (await client.server_time())["serverTime"] == 1620990789123

    @pytest.mark.asyncio
    async def test_load_markets(self, client: LbankClient) -> None:
        self._mock_response(client, exchange_info_payload())
        assert len(await client.load_markets()) == 2

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, client: LbankClient) -> None:
        self._mock_response(client, ticker_payload())
        assert (await client.fetch_ticker("BTCUSDT"))["bidPrice"] == "67200.00"

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, client: LbankClient) -> None:
        self._mock_response(client, klines_payload(3))
        assert len(await client.fetch_ohlcv("BTCUSDT", limit=3)) == 3

    @pytest.mark.asyncio
    async def test_fetch_orderbook(self, client: LbankClient) -> None:
        self._mock_response(client, depth_payload())
        assert "bids" in await client.fetch_orderbook("BTCUSDT")

    @pytest.mark.asyncio
    async def test_fetch_recent_trades(self, client: LbankClient) -> None:
        self._mock_response(client, trades_payload())
        assert len(await client.fetch_recent_trades("BTCUSDT")) == 2

    @pytest.mark.asyncio
    async def test_fetch_funding_rate(self, client: LbankClient) -> None:
        self._mock_response(client, funding_rate_payload())
        assert (await client.fetch_funding_rate("BTCUSDT"))["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_open_interest(self, client: LbankClient) -> None:
        self._mock_response(client, open_interest_payload())
        assert (await client.fetch_open_interest("BTCUSDT"))["symbol"] == "BTCUSDT"


class TestKcexClient(_ClientTestMixin):
    """Tests for the KCEX client."""

    @pytest.fixture
    def client(self) -> KcexClient:
        cfg = ExchangeClientConfig.for_exchange("kcex", api_key="k", api_secret="s")
        return KcexClient(cfg)

    @pytest.mark.asyncio
    async def test_ping(self, client: KcexClient) -> None:
        self._mock_response(client, PING_OK)
        assert await client.ping() == {}

    @pytest.mark.asyncio
    async def test_server_time(self, client: KcexClient) -> None:
        self._mock_response(client, SERVER_TIME_OK)
        assert (await client.server_time())["serverTime"] == 1620990789123

    @pytest.mark.asyncio
    async def test_load_markets(self, client: KcexClient) -> None:
        self._mock_response(client, exchange_info_payload())
        assert len(await client.load_markets()) == 2

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, client: KcexClient) -> None:
        self._mock_response(client, ticker_payload())
        assert (await client.fetch_ticker("BTCUSDT"))["bidPrice"] == "67200.00"

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, client: KcexClient) -> None:
        self._mock_response(client, klines_payload(3))
        assert len(await client.fetch_ohlcv("BTCUSDT", limit=3)) == 3

    @pytest.mark.asyncio
    async def test_fetch_orderbook(self, client: KcexClient) -> None:
        self._mock_response(client, depth_payload())
        assert "bids" in await client.fetch_orderbook("BTCUSDT")

    @pytest.mark.asyncio
    async def test_fetch_recent_trades(self, client: KcexClient) -> None:
        self._mock_response(client, trades_payload())
        assert len(await client.fetch_recent_trades("BTCUSDT")) == 2

    @pytest.mark.asyncio
    async def test_fetch_funding_rate(self, client: KcexClient) -> None:
        self._mock_response(client, funding_rate_payload())
        assert (await client.fetch_funding_rate("BTCUSDT"))["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_open_interest(self, client: KcexClient) -> None:
        self._mock_response(client, open_interest_payload())
        assert (await client.fetch_open_interest("BTCUSDT"))["symbol"] == "BTCUSDT"


class TestOurbitClient(_ClientTestMixin):
    """Tests for the Ourbit client."""

    @pytest.fixture
    def client(self) -> OurbitClient:
        cfg = ExchangeClientConfig.for_exchange("ourbit", api_key="k", api_secret="s")
        return OurbitClient(cfg)

    @pytest.mark.asyncio
    async def test_ping(self, client: OurbitClient) -> None:
        self._mock_response(client, PING_OK)
        assert await client.ping() == {}

    @pytest.mark.asyncio
    async def test_server_time(self, client: OurbitClient) -> None:
        self._mock_response(client, SERVER_TIME_OK)
        assert (await client.server_time())["serverTime"] == 1620990789123

    @pytest.mark.asyncio
    async def test_load_markets(self, client: OurbitClient) -> None:
        self._mock_response(client, exchange_info_payload())
        assert len(await client.load_markets()) == 2

    @pytest.mark.asyncio
    async def test_fetch_ticker(self, client: OurbitClient) -> None:
        self._mock_response(client, ticker_payload())
        assert (await client.fetch_ticker("BTCUSDT"))["bidPrice"] == "67200.00"

    @pytest.mark.asyncio
    async def test_fetch_ohlcv(self, client: OurbitClient) -> None:
        self._mock_response(client, klines_payload(3))
        assert len(await client.fetch_ohlcv("BTCUSDT", limit=3)) == 3

    @pytest.mark.asyncio
    async def test_fetch_orderbook(self, client: OurbitClient) -> None:
        self._mock_response(client, depth_payload())
        assert "bids" in await client.fetch_orderbook("BTCUSDT")

    @pytest.mark.asyncio
    async def test_fetch_recent_trades(self, client: OurbitClient) -> None:
        self._mock_response(client, trades_payload())
        assert len(await client.fetch_recent_trades("BTCUSDT")) == 2

    @pytest.mark.asyncio
    async def test_fetch_funding_rate(self, client: OurbitClient) -> None:
        self._mock_response(client, funding_rate_payload())
        assert (await client.fetch_funding_rate("BTCUSDT"))["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_fetch_open_interest(self, client: OurbitClient) -> None:
        self._mock_response(client, open_interest_payload())
        assert (await client.fetch_open_interest("BTCUSDT"))["symbol"] == "BTCUSDT"


# ═══════════════════════════════════════════════════════════════
# Edge cases
# ═══════════════════════════════════════════════════════════════


class TestEdgeCases:
    """Edge cases for the exchange client layer."""

    def test_config_default_timout(self) -> None:
        cfg = ExchangeClientConfig()
        assert cfg.timeout == 30.0

    def test_config_for_exchange_case_insensitive(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("TOOBIT")
        assert cfg.exchange_name == "toobit"

    def test_rate_limit_error_default_retry_after(self) -> None:
        err = RateLimitError("too fast", exchange="test")
        assert err.retry_after is None

    def test_error_hierarchy(self) -> None:
        assert issubclass(RateLimitError, ExchangeClientError)
        assert issubclass(TimeoutError, ExchangeClientError)
        assert issubclass(NetworkError, ExchangeClientError)
        assert issubclass(AuthenticationError, ExchangeClientError)
        assert issubclass(ExchangeUnavailableError, ExchangeClientError)

    @pytest.mark.asyncio
    async def test_client_lifecycle(self, config: ExchangeClientConfig) -> None:
        client = ToobitClient(config)
        assert not client._closed
        assert client.config.exchange_name == "toobit"
        await client.close()
        assert client._closed
        # second close should be safe
        await client.close()

    @pytest.mark.asyncio
    async def test_sign_adds_api_key_header(self, config: ExchangeClientConfig) -> None:
        cfg = ExchangeClientConfig.for_exchange("toobit", api_key="my_api_key")
        client = ToobitClient(cfg)
        args: dict = {"method": "GET", "url": "https://test.com/path"}
        client._sign(args)
        assert args.get("headers", {}).get("X-MBX-APIKEY") == "my_api_key"

    @pytest.mark.asyncio
    async def test_sign_no_api_key_no_header(self, config: ExchangeClientConfig) -> None:
        cfg = ExchangeClientConfig.for_exchange("toobit", api_key="")
        client = ToobitClient(cfg)
        args: dict = {"method": "GET", "url": "https://test.com/path"}
        client._sign(args)
        # No header should be set if api_key is empty
        assert "headers" not in args or "X-MBX-APIKEY" not in args.get("headers", {})

    def test_build_request_args_with_params_and_body(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("toobit", api_key="k")
        client = ToobitClient(cfg)
        args = client._build_request_args(
            "POST", "https://api.test.com/order",
            params={"symbol": "BTCUSDT"},
            json_body={"quantity": "1.0"},
            signed=True,
        )
        assert args["method"] == "POST"
        assert args["url"] == "https://api.test.com/order"
        assert args["params"] == {"symbol": "BTCUSDT"}
        assert args["json"] == {"quantity": "1.0"}
        assert "X-MBX-APIKEY" in args.get("headers", {})

    def test_build_request_args_minimal(self) -> None:
        cfg = ExchangeClientConfig.for_exchange("toobit")
        client = ToobitClient(cfg)
        args = client._build_request_args("GET", "https://api.test.com/ping", None, None, False)
        assert args["method"] == "GET"
        assert "params" not in args
        assert "json" not in args

    @pytest.mark.asyncio
    async def test_request_with_params(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response({"result": "ok"}))
            mock_ensure.return_value = mock_http
            result = await client._request("GET", "/path", params={"key": "value"})
            assert result == {"result": "ok"}

    @pytest.mark.asyncio
    async def test_request_with_json_body(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            mock_http.request = AsyncMock(return_value=_make_response({"id": "order123"}))
            mock_ensure.return_value = mock_http
            result = await client._request("POST", "/order", json_body={"symbol": "BTCUSDT"})
            assert result == {"id": "order123"}

    def test_parse_retry_after_valid(self, client: ToobitClient) -> None:
        resp = httpx.Response(429, content=b"", headers={"Retry-After": "30"})
        assert client._parse_retry_after(resp) == 30.0

    def test_parse_retry_after_missing(self, client: ToobitClient) -> None:
        resp = httpx.Response(429, content=b"")
        assert client._parse_retry_after(resp) is None

    def test_parse_retry_after_invalid(self, client: ToobitClient) -> None:
        resp = httpx.Response(429, content=b"", headers={"Retry-After": "abc"})
        assert client._parse_retry_after(resp) is None

    @pytest.mark.asyncio
    async def test_http_error_with_non_json_body(self, client: ToobitClient) -> None:
        with patch.object(client, "_ensure_client") as mock_ensure:
            mock_http = AsyncMock()
            resp = httpx.Response(400, content=b"Some plain text error")
            mock_http.request = AsyncMock(return_value=resp)
            mock_ensure.return_value = mock_http
            with pytest.raises(ExchangeError, match="400"):
                await client._request("GET", "/test")

    @pytest.mark.asyncio
    async def test_close_already_closed(self, client: ToobitClient) -> None:
        """Close a client that was never opened — should be safe."""
        await client.close()
        assert client._closed
        await client.close()
        assert client._closed

    def test_config_for_exchange_missing_returns_basic(self) -> None:
        """Unknown exchange names get a basic config with just the name."""
        cfg = ExchangeClientConfig.for_exchange("unknown_exchange")
        assert cfg.exchange_name == "unknown_exchange"
        assert cfg.base_url == ""
