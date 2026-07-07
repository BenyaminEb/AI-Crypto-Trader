"""Tests for ExecutionRouter."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from crypto_trader.application.execution.base import (
    ExecutionCommand,
    ExecutionMode,
    OrderCommandType,
)
from crypto_trader.application.execution.execution_client import (
    BaseExecutionClient,
    ExecutionClientFactory,
    ExecutionClientRegistry,
    PaperExecutionClient,
)
from crypto_trader.application.execution.router import ExecutionRouter


@pytest_asyncio.fixture
async def router() -> ExecutionRouter:
    """Router with factory that returns fresh mocks on each create()."""
    call_count = 0

    def _create(name: str, **kwargs: object) -> AsyncMock:
        nonlocal call_count
        call_count += 1
        client = AsyncMock(spec=BaseExecutionClient)
        client.name = name
        client._call_count = call_count
        return client

    mock_factory = MagicMock(spec=ExecutionClientFactory)
    mock_factory.create.side_effect = _create

    return ExecutionRouter(mock_factory)


class TestExecutionRouter:
    def test_set_route_get_client_creates_and_caches(
        self, router: ExecutionRouter
    ) -> None:
        router.set_route(ExecutionMode.PAPER, "paper")
        client1 = router.get_client(ExecutionMode.PAPER)
        client2 = router.get_client(ExecutionMode.PAPER)
        assert client1 is client2  # cached
        assert client1.name == "paper"
        router._factory.create.assert_called_once_with("paper")

    def test_missing_route_raises_value_error(
        self, router: ExecutionRouter
    ) -> None:
        with pytest.raises(ValueError, match="No route configured"):
            router.get_client(ExecutionMode.LIVE)

    def test_clear_cache_drops_instances(
        self, router: ExecutionRouter
    ) -> None:
        router.set_route(ExecutionMode.PAPER, "paper")
        client1 = router.get_client(ExecutionMode.PAPER)
        router.clear_cache()
        client2 = router.get_client(ExecutionMode.PAPER)
        assert client1 is not client2

    def test_set_route_drops_cache(self, router: ExecutionRouter) -> None:
        router.set_route(ExecutionMode.PAPER, "paper")
        client1 = router.get_client(ExecutionMode.PAPER)
        router.set_route(ExecutionMode.PAPER, "paper")  # same name
        client2 = router.get_client(ExecutionMode.PAPER)
        assert client1 is not client2

    @pytest.mark.asyncio
    async def test_route_dispatches_to_correct_client(
        self, router: ExecutionRouter
    ) -> None:
        router.set_route(ExecutionMode.PAPER, "paper")

        cmd = ExecutionCommand(
            command_id="cmd-1",
            command_type=OrderCommandType.CREATE,
            signal=None,
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.1"),
        )
        object.__setattr__(cmd, "_execution_mode", ExecutionMode.PAPER)
        result = await router.route(cmd)
        client = router.get_client(ExecutionMode.PAPER)
        client.submit_order.assert_called_once_with(cmd)

    @pytest.mark.asyncio
    async def test_route_defaults_to_paper(self, router: ExecutionRouter) -> None:
        router.set_route(ExecutionMode.PAPER, "paper")
        cmd = ExecutionCommand(
            command_id="cmd-1",
            command_type=OrderCommandType.CREATE,
            signal=None,
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.1"),
        )
        # No _execution_mode set — should default to PAPER
        result = await router.route(cmd)
        client = router.get_client(ExecutionMode.PAPER)
        client.submit_order.assert_called_once_with(cmd)
