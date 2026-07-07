"""Tests for PromptBuilder."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.ai.base import DecisionContext
from crypto_trader.application.ai.prompt_builder import PromptBuilder


class TestPromptBuilder:
    def test_build_trading_prompt_returns_string(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            indicators={"rsi": 55.0},
            market_data={"close": 50000},
            positions=[{"side": "LONG", "size": 0.5}],
            portfolio={"total_equity": 10000},
        )
        prompt = PromptBuilder.build_trading_prompt(ctx, strategy_type="trend_following")
        assert isinstance(prompt, str)
        assert "binance" in prompt
        assert "BTC/USDT" in prompt
        assert "rsi" in prompt
        assert "BUY, SELL, or HOLD" in prompt

    def test_build_trading_prompt_minimal_context(self) -> None:
        ctx = DecisionContext(
            exchange="kraken",
            symbol="ETH/USDT",
            timeframe="15m",
        )
        prompt = PromptBuilder.build_trading_prompt(ctx)
        assert "kraken" in prompt
        assert "ETH/USDT" in prompt

    def test_build_analysis_prompt_returns_string(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            indicators={"macd": 100},
            market_data={"volume": 5000},
        )
        prompt = PromptBuilder.build_analysis_prompt(ctx)
        assert isinstance(prompt, str)
        assert "Analyze" in prompt
        assert "support/resistance" in prompt
