"""Tests for AIProviderRegistry and AIProviderFactory."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from crypto_trader.application.ai.base import BaseAIProvider
from crypto_trader.application.ai.provider_registry import (
    AIProviderFactory,
    AIProviderRegistry,
)
from crypto_trader.application.ai.providers import OpenAIProvider


class TestAIProviderRegistry:
    def test_register_and_get(self) -> None:
        reg = AIProviderRegistry()
        reg.register("openai", OpenAIProvider)
        assert reg.get("openai") is OpenAIProvider

    def test_get_returns_none_for_missing(self) -> None:
        reg = AIProviderRegistry()
        assert reg.get("nonexistent") is None

    def test_list(self) -> None:
        reg = AIProviderRegistry()
        reg.register("openai", OpenAIProvider)
        assert reg.list() == ["openai"]

    def test_contains(self) -> None:
        reg = AIProviderRegistry()
        reg.register("openai", OpenAIProvider)
        assert "openai" in reg
        assert "unknown" not in reg

    def test_len(self) -> None:
        reg = AIProviderRegistry()
        assert len(reg) == 0
        reg.register("openai", OpenAIProvider)
        assert len(reg) == 1


class TestAIProviderFactory:
    def test_create_returns_instance(self) -> None:
        reg = AIProviderRegistry()
        reg.register("openai", OpenAIProvider)
        factory = AIProviderFactory(reg)
        provider = factory.create("openai")
        assert isinstance(provider, OpenAIProvider)

    def test_missing_name_raises_value_error(self) -> None:
        reg = AIProviderRegistry()
        factory = AIProviderFactory(reg)
        with pytest.raises(ValueError, match="Unknown AI provider"):
            factory.create("nonexistent")
