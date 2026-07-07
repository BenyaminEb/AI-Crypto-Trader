"""AI provider stubs — interface only, no implementations.

All providers raise NotImplementedError. Real implementations
require API keys and external HTTP clients.
"""
from __future__ import annotations

from typing import Any

from crypto_trader.application.ai.base import (
    BaseAIProvider,
    DecisionRequest,
    DecisionResponse,
)


class OpenAIProvider(BaseAIProvider):
    """OpenAI provider stub — not implemented."""

    @property
    def name(self) -> str:
        return "openai"

    async def decide(self, request: DecisionRequest) -> DecisionResponse:
        raise NotImplementedError("OpenAI provider not implemented")

    async def health(self) -> dict[str, Any]:
        return {"status": "not_implemented"}


class DeepSeekProvider(BaseAIProvider):
    """DeepSeek provider stub — not implemented."""

    @property
    def name(self) -> str:
        return "deepseek"

    async def decide(self, request: DecisionRequest) -> DecisionResponse:
        raise NotImplementedError("DeepSeek provider not implemented")

    async def health(self) -> dict[str, Any]:
        return {"status": "not_implemented"}


class AnthropicProvider(BaseAIProvider):
    """Anthropic provider stub — not implemented."""

    @property
    def name(self) -> str:
        return "anthropic"

    async def decide(self, request: DecisionRequest) -> DecisionResponse:
        raise NotImplementedError("Anthropic provider not implemented")

    async def health(self) -> dict[str, Any]:
        return {"status": "not_implemented"}


class LocalLLMProvider(BaseAIProvider):
    """Local LLM provider stub — not implemented."""

    @property
    def name(self) -> str:
        return "local_llm"

    async def decide(self, request: DecisionRequest) -> DecisionResponse:
        raise NotImplementedError("Local LLM provider not implemented")

    async def health(self) -> dict[str, Any]:
        return {"status": "not_implemented"}
