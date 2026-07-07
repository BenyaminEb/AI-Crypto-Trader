"""Tests for FeatureExtractor."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.ai.base import DecisionContext
from crypto_trader.application.ai.feature_extractor import (
    FeatureExtractor,
)


class TestFeatureExtractor:
    def test_extract_technical_features_returns_decimal_dict(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            indicators={"rsi": 55.0, "macd": 100.5},
        )
        features = FeatureExtractor.extract_technical_features(ctx)
        assert isinstance(features, dict)
        assert "rsi" in features
        assert "macd" in features
        assert isinstance(features["rsi"], Decimal)

    def test_extract_technical_features_empty_context(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
        )
        features = FeatureExtractor.extract_technical_features(ctx)
        assert features == {}

    def test_extract_technical_features_skips_non_numeric(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            indicators={"rsi": "not_a_number", "macd": 50},
        )
        features = FeatureExtractor.extract_technical_features(ctx)
        assert "macd" in features
        assert "rsi" not in features

    def test_extract_market_features_returns_decimal_dict(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            market_data={"close": 50000, "volume": 1000.5},
        )
        features = FeatureExtractor.extract_market_features(ctx)
        assert isinstance(features, dict)
        assert "close" in features
        assert "volume" in features

    def test_extract_market_features_empty_context(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
        )
        features = FeatureExtractor.extract_market_features(ctx)
        assert features == {}
