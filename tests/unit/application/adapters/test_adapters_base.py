"""Tests for exchange execution clients."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from crypto_trader.application.adapters.base import (
    ExchangeExecutionClient,
    _map_state,
)
from crypto_trader.application.adapters.bitunix import BitunixExecutionClient
from crypto_trader.application.adapters.kcex import KcexExecutionClient
from crypto_trader.application.adapters.lbank import LbankExecutionClient
from crypto_trader.application.adapters.mexc import MexcExecutionClient
from crypto_trader.application.adapters.ourbit import OurbitExecutionClient
from crypto_trader.application.adapters.toobit import ToobitExecutionClient
from crypto_trader.application.execution.base import (
    ExecutionMode,
    ExecutionState,
)


class TestExchangeExecutionClientABC:
    def test_cannot_instantiate_abc(self) -> None:
        with pytest.raises(TypeError):
            ExchangeExecutionClient(exchange_adapter=MagicMock())  # type: ignore[abstract]


class TestToobitExecutionClient:
    def test_name(self) -> None:
        client = ToobitExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "toobit"

    def test_mode(self) -> None:
        client = ToobitExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestOurbitExecutionClient:
    def test_name(self) -> None:
        client = OurbitExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "ourbit"

    def test_mode(self) -> None:
        client = OurbitExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestBitunixExecutionClient:
    def test_name(self) -> None:
        client = BitunixExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "bitunix"

    def test_mode(self) -> None:
        client = BitunixExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestMexcExecutionClient:
    def test_name(self) -> None:
        client = MexcExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "mexc"

    def test_mode(self) -> None:
        client = MexcExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestLbankExecutionClient:
    def test_name(self) -> None:
        client = LbankExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "lbank"

    def test_mode(self) -> None:
        client = LbankExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestKcexExecutionClient:
    def test_name(self) -> None:
        client = KcexExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "kcex"

    def test_mode(self) -> None:
        client = KcexExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestMapState:
    def test_new_maps_to_acknowledged(self) -> None:
        assert _map_state("NEW") == ExecutionState.ACKNOWLEDGED

    def test_partially_filled(self) -> None:
        assert _map_state("PARTIALLY_FILLED") == ExecutionState.PARTIALLY_FILLED

    def test_filled(self) -> None:
        assert _map_state("FILLED") == ExecutionState.FILLED

    def test_canceled_us_spelling(self) -> None:
        assert _map_state("CANCELED") == ExecutionState.CANCELLED

    def test_cancelled(self) -> None:
        assert _map_state("CANCELLED") == ExecutionState.CANCELLED

    def test_expired(self) -> None:
        assert _map_state("EXPIRED") == ExecutionState.EXPIRED

    def test_rejected(self) -> None:
        assert _map_state("REJECTED") == ExecutionState.REJECTED

    def test_pending(self) -> None:
        assert _map_state("PENDING") == ExecutionState.PENDING

    def test_unknown_defaults_to_pending(self) -> None:
        assert _map_state("UNKNOWN") == ExecutionState.PENDING

    def test_case_insensitive(self) -> None:
        assert _map_state("filled") == ExecutionState.FILLED
        assert _map_state("Filled") == ExecutionState.FILLED
