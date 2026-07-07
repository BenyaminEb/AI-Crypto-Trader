"""Tests for ExecutionAdapterRegistry and ExecutionAdapterFactory."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.adapters.registry import (
    ExecutionAdapterFactory,
    ExecutionAdapterRegistry,
)
from crypto_trader.application.adapters.toobit import ToobitExecutionClient


class TestExecutionAdapterRegistry:
    def test_register_and_get(self) -> None:
        reg = ExecutionAdapterRegistry()
        reg.register("toobit", ToobitExecutionClient)
        assert reg.get("toobit") is ToobitExecutionClient

    def test_get_returns_none_for_missing(self) -> None:
        reg = ExecutionAdapterRegistry()
        assert reg.get("nonexistent") is None

    def test_list(self) -> None:
        reg = ExecutionAdapterRegistry()
        reg.register("toobit", ToobitExecutionClient)
        assert reg.list() == ["toobit"]

    def test_contains(self) -> None:
        reg = ExecutionAdapterRegistry()
        reg.register("toobit", ToobitExecutionClient)
        assert "toobit" in reg
        assert "unknown" not in reg

    def test_len(self) -> None:
        reg = ExecutionAdapterRegistry()
        assert len(reg) == 0
        reg.register("toobit", ToobitExecutionClient)
        assert len(reg) == 1

    def test_case_insensitive(self) -> None:
        reg = ExecutionAdapterRegistry()
        reg.register("Toobit", ToobitExecutionClient)
        assert reg.get("toobit") is ToobitExecutionClient
        assert reg.get("TOOBIT") is ToobitExecutionClient


class TestExecutionAdapterFactory:
    def test_create_returns_instance(self) -> None:
        reg = ExecutionAdapterRegistry()
        reg.register("toobit", ToobitExecutionClient)
        factory = ExecutionAdapterFactory(reg)
        adapter = MagicMock()
        client = factory.create("toobit", exchange_adapter=adapter)
        assert isinstance(client, ToobitExecutionClient)

    def test_missing_name_raises_value_error(self) -> None:
        reg = ExecutionAdapterRegistry()
        factory = ExecutionAdapterFactory(reg)
        with pytest.raises(ValueError, match="Unknown execution adapter"):
            factory.create("nonexistent", exchange_adapter=MagicMock())
