"""Tests for AI provider stubs."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.ai.base import DecisionRequest, DecisionContext
from crypto_trader.application.ai.providers import (
    AnthropicProvider,
    DeepSeekProvider,
    LocalLLMProvider,
    OpenAIProvider,
)


class TestOpenAIProvider:
    @pytest.mark.asyncio
    async def test_name(self) -> None:
        provider = OpenAIProvider()
        assert provider.name == "openai"

    @pytest.mark.asyncio
    async def test_decide_raises_not_implemented(self) -> None:
        provider = OpenAIProvider()
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        req = DecisionRequest(request_id="r1", context=ctx)
        with pytest.raises(NotImplementedError):
            await provider.decide(req)

    @pytest.mark.asyncio
    async def test_health_returns_dict(self) -> None:
        provider = OpenAIProvider()
        result = await provider.health()
        assert result == {"status": "not_implemented"}


class TestDeepSeekProvider:
    @pytest.mark.asyncio
    async def test_name(self) -> None:
        provider = DeepSeekProvider()
        assert provider.name == "deepseek"

    @pytest.mark.asyncio
    async def test_decide_raises_not_implemented(self) -> None:
        provider = DeepSeekProvider()
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        req = DecisionRequest(request_id="r1", context=ctx)
        with pytest.raises(NotImplementedError):
            await provider.decide(req)

    @pytest.mark.asyncio
    async def test_health_returns_dict(self) -> None:
        provider = DeepSeekProvider()
        result = await provider.health()
        assert result == {"status": "not_implemented"}


class TestAnthropicProvider:
    @pytest.mark.asyncio
    async def test_name(self) -> None:
        provider = AnthropicProvider()
        assert provider.name == "anthropic"

    @pytest.mark.asyncio
    async def test_decide_raises_not_implemented(self) -> None:
        provider = AnthropicProvider()
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        req = DecisionRequest(request_id="r1", context=ctx)
        with pytest.raises(NotImplementedError):
            await provider.decide(req)

    @pytest.mark.asyncio
    async def test_health_returns_dict(self) -> None:
        provider = AnthropicProvider()
        result = await provider.health()
        assert result == {"status": "not_implemented"}


class TestLocalLLMProvider:
    @pytest.mark.asyncio
    async def test_name(self) -> None:
        provider = LocalLLMProvider()
        assert provider.name == "local_llm"

    @pytest.mark.asyncio
    async def test_decide_raises_not_implemented(self) -> None:
        provider = LocalLLMProvider()
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        req = DecisionRequest(request_id="r1", context=ctx)
        with pytest.raises(NotImplementedError):
            await provider.decide(req)

    @pytest.mark.asyncio
    async def test_health_returns_dict(self) -> None:
        provider = LocalLLMProvider()
        result = await provider.health()
        assert result == {"status": "not_implemented"}
