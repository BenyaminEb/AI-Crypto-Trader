"""Tests for fixtures module — mock engines, mock signals, synthetic OHLCV."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, PropertyMock

import pytest
import pytest_asyncio

from crypto_trader.application.system_validation.fixtures import (
    MockMarketDataService,
    create_mock_engines,
    make_mock_signal,
)
from crypto_trader.application.system_validation.test_datasets import (
    synthetic_ohlcv_generator,
)
from crypto_trader.application.strategy.base import (
    Signal,
    SignalConfidence,
    TradingDecision,
)
from crypto_trader.domain.market.models.models import OHLCV


class TestCreateMockEngines:
    """Test create_mock_engines returns correct structure."""

    def test_returns_dict_with_all_six_engines(self):
        engines = create_mock_engines()
        assert isinstance(engines, dict)
        assert set(engines.keys()) == {
            "market_data", "indicator_engine", "strategy_engine",
            "risk_engine", "paper_trading", "portfolio_engine",
        }

    def test_all_entries_are_magic_mock(self):
        engines = create_mock_engines()
        for key, val in engines.items():
            assert isinstance(val, MagicMock), f"{key} is not MagicMock"

    def test_accepts_provided_engines(self):
        md = MagicMock()
        ie = MagicMock()
        engines = create_mock_engines(market_data=md, indicator_engine=ie)
        assert engines["market_data"] is md
        assert engines["indicator_engine"] is ie
        assert isinstance(engines["strategy_engine"], MagicMock)

    def test_all_provided_engines(self):
        md = MagicMock()
        ie = MagicMock()
        se = MagicMock()
        re = MagicMock()
        pt = MagicMock()
        pe = MagicMock()
        engines = create_mock_engines(
            market_data=md, indicator_engine=ie, strategy_engine=se,
            risk_engine=re, paper_trading=pt, portfolio_engine=pe,
        )
        assert engines["market_data"] is md
        assert engines["indicator_engine"] is ie
        assert engines["strategy_engine"] is se
        assert engines["risk_engine"] is re
        assert engines["paper_trading"] is pt
        assert engines["portfolio_engine"] is pe

    def test_none_values_still_mocked(self):
        engines = create_mock_engines(market_data=None)
        assert isinstance(engines["market_data"], MagicMock)


class TestMockMarketDataService:
    """Test MockMarketDataService behavior."""

    @pytest.mark.asyncio
    async def test_get_ohlcv_raises_type_error(self):
        """Confirm known bug: deterministic_ohlcv passes interval kwarg."""
        svc = MockMarketDataService()
        with pytest.raises(TypeError, match="unexpected keyword argument 'interval'"):
            await svc.get_ohlcv()

    @pytest.mark.asyncio
    async def test_get_ohlcv_tracks_calls_before_error(self):
        """Call tracking happens before the OHLCV construction error."""
        svc = MockMarketDataService()
        with pytest.raises(TypeError):
            await svc.get_ohlcv("binance", "ETH/USDT", "4h", 50)
        assert len(svc.ohlcv_calls) == 1
        call = svc.ohlcv_calls[0]
        assert call["exchange"] == "binance"
        assert call["symbol"] == "ETH/USDT"
        assert call["interval"] == "4h"
        assert call["limit"] == 50

    @pytest.mark.asyncio
    async def test_get_ohlcv_tracks_multiple_calls(self):
        svc = MockMarketDataService()
        for _ in range(3):
            try:
                await svc.get_ohlcv(limit=10)
            except TypeError:
                pass
        assert len(svc.ohlcv_calls) == 3

    @pytest.mark.asyncio
    async def test_get_latest_ticker_returns_none(self):
        svc = MockMarketDataService()
        result = await svc.get_latest_ticker("paper", "BTC/USDT")
        assert result is None

    @pytest.mark.asyncio
    async def test_get_latest_ticker_tracks_calls(self):
        svc = MockMarketDataService()
        await svc.get_latest_ticker("binance", "ETH/USDT")
        assert len(svc.ticker_calls) == 1
        call = svc.ticker_calls[0]
        assert call["exchange"] == "binance"
        assert call["symbol"] == "ETH/USDT"

    @pytest.mark.asyncio
    async def test_get_latest_ticker_tracks_multiple(self):
        svc = MockMarketDataService()
        await svc.get_latest_ticker("a", "b")
        await svc.get_latest_ticker("c", "d")
        assert len(svc.ticker_calls) == 2

    def test_ohlcv_calls_property_returns_copy(self):
        svc = MockMarketDataService()
        calls = svc.ohlcv_calls
        calls.append({"extra": True})
        assert len(svc.ohlcv_calls) == 0

    def test_ticker_calls_property_returns_copy(self):
        svc = MockMarketDataService()
        calls = svc.ticker_calls
        calls.append({"extra": True})
        assert len(svc.ticker_calls) == 0

    @pytest.mark.asyncio
    async def test_reset_clears_call_tracking(self):
        svc = MockMarketDataService()
        with pytest.raises(TypeError):
            await svc.get_ohlcv(limit=5)
        await svc.get_latest_ticker("paper", "BTC/USDT")
        assert len(svc.ohlcv_calls) == 1
        assert len(svc.ticker_calls) == 1
        svc.reset()
        assert len(svc.ohlcv_calls) == 0
        assert len(svc.ticker_calls) == 0

    def test_constructor_defaults(self):
        svc = MockMarketDataService(dataset="down", default_candles=50)
        assert svc._dataset == "down"
        assert svc._default_candles == 50


class TestMakeMockSignal:
    """Test make_mock_signal creates Signal objects correctly."""

    def test_returns_signal(self):
        signal = make_mock_signal()
        assert isinstance(signal, Signal)

    def test_default_values(self):
        signal = make_mock_signal()
        assert signal.strategy == "test_strategy"
        assert signal.strategy_version == "1.0.0"
        assert signal.exchange == "paper"
        assert signal.symbol == "BTC/USDT"
        assert signal.timeframe == "1h"
        assert signal.decision == TradingDecision.ENTRY_LONG
        assert signal.confidence == SignalConfidence.HIGH
        assert signal.price == Decimal("50000")
        assert signal.quantity == Decimal("1.0")
        assert signal.reason == "test signal"
        assert signal.indicator_values == {}

    def test_custom_decision(self):
        signal = make_mock_signal(decision=TradingDecision.EXIT_SHORT)
        assert signal.decision == TradingDecision.EXIT_SHORT

    def test_custom_symbol(self):
        signal = make_mock_signal(symbol="ETH/USDT")
        assert signal.symbol == "ETH/USDT"

    def test_custom_exchange(self):
        signal = make_mock_signal(exchange="binance")
        assert signal.exchange == "binance"

    def test_custom_price(self):
        signal = make_mock_signal(price=Decimal("100"))
        assert signal.price == Decimal("100")

    def test_custom_quantity(self):
        signal = make_mock_signal(quantity=Decimal("0.5"))
        assert signal.quantity == Decimal("0.5")

    def test_custom_confidence(self):
        signal = make_mock_signal(confidence=SignalConfidence.LOW)
        assert signal.confidence == SignalConfidence.LOW

    def test_all_trading_decisions(self):
        for decision in TradingDecision:
            signal = make_mock_signal(decision=decision)
            assert signal.decision == decision

    def test_has_timestamp(self):
        signal = make_mock_signal()
        assert signal.timestamp is not None


class TestSyntheticOHLCVGeneratorInFixtures:
    """Test synthetic_ohlcv_generator yields correct number of candles."""

    def test_yields_correct_count(self):
        result = synthetic_ohlcv_generator(pattern="up", count=100, seed=42)
        assert len(result) == 100

    def test_yields_zero_count(self):
        result = synthetic_ohlcv_generator(pattern="up", count=0, seed=42)
        assert len(result) == 0

    def test_yields_single_candle(self):
        result = synthetic_ohlcv_generator(pattern="up", count=1, seed=42)
        assert len(result) == 1
        o, h, l, c, v = result[0]
        assert h >= max(o, c)
        assert l <= min(o, c)

    @pytest.mark.parametrize("count", [1, 5, 50, 200])
    def test_various_counts(self, count):
        result = synthetic_ohlcv_generator(pattern="range", count=count, seed=42)
        assert len(result) == count
