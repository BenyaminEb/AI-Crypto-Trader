"""Tests for execution clients, registry, factory."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from crypto_trader.application.execution.base import (
    AccountBalance,
    ExecutionCommand,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
    OrderCommandType,
)
from crypto_trader.application.execution.execution_client import (
    BaseExecutionClient,
    ExecutionClientFactory,
    ExecutionClientRegistry,
    LiveExecutionClient,
    PaperExecutionClient,
    SandboxExecutionClient,
)
from crypto_trader.domain.trading.value_objects import OrderStatus


class TestBaseExecutionClient:
    def test_cannot_instantiate_abc(self) -> None:
        with pytest.raises(TypeError):
            BaseExecutionClient()  # type: ignore[abstract]


class TestExecutionClientRegistry:
    def test_register_and_get(self) -> None:
        reg = ExecutionClientRegistry()
        reg.register("paper", PaperExecutionClient)
        assert reg.get("paper") is PaperExecutionClient

    def test_get_returns_none_for_missing(self) -> None:
        reg = ExecutionClientRegistry()
        assert reg.get("nonexistent") is None

    def test_list(self) -> None:
        reg = ExecutionClientRegistry()
        reg.register("paper", PaperExecutionClient)
        reg.register("sandbox", SandboxExecutionClient)
        reg.register("live", LiveExecutionClient)
        assert reg.list() == ["live", "paper", "sandbox"]

    def test_contains(self) -> None:
        reg = ExecutionClientRegistry()
        reg.register("paper", PaperExecutionClient)
        assert "paper" in reg
        assert "nonexistent" not in reg

    def test_len(self) -> None:
        reg = ExecutionClientRegistry()
        assert len(reg) == 0
        reg.register("paper", PaperExecutionClient)
        assert len(reg) == 1


class TestExecutionClientFactory:
    def test_create_returns_instance(self) -> None:
        reg = ExecutionClientRegistry()
        reg.register("paper", PaperExecutionClient)
        factory = ExecutionClientFactory(reg)
        client = factory.create("paper", paper_engine=MagicMock())
        assert isinstance(client, PaperExecutionClient)

    def test_missing_name_raises_value_error(self) -> None:
        factory = ExecutionClientFactory()
        with pytest.raises(ValueError, match="Unknown execution client"):
            factory.create("nonexistent")


class TestPaperExecutionClient:
    @pytest_asyncio.fixture
    async def client(self) -> PaperExecutionClient:
        engine = AsyncMock()
        engine.place_order.return_value = AsyncMock(
            filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"),
            last_filled_price=Decimal("50000"),
            cumulative_commission=Decimal("0.001"),
            execution_time=MagicMock(),
            status=OrderStatus.FILLED,
        )
        engine.account.balances = {"USDT": Decimal("10000")}
        return PaperExecutionClient(paper_engine=engine)

    @pytest.mark.asyncio
    async def test_submit_order_creates_execution_order(
        self, client: PaperExecutionClient
    ) -> None:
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
        result = await client.submit_order(cmd)
        assert isinstance(result, ExecutionOrder)
        assert result.symbol == "BTC/USDT"
        assert result.quantity == Decimal("0.1")

    @pytest.mark.asyncio
    async def test_cancel_order_returns_cancelled(
        self, client: PaperExecutionClient
    ) -> None:
        client._engine.cancel_order.return_value = AsyncMock(
            filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"),
            last_filled_price=Decimal("50000"),
            cumulative_commission=Decimal("0.001"),
            execution_time=MagicMock(),
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            status=OrderStatus.CANCELLED,
        )
        result = await client.cancel_order("ord-1", "ex-ord-1")
        assert result.state == ExecutionState.CANCELLED

    @pytest.mark.asyncio
    async def test_cancel_order_none_raises(
        self, client: PaperExecutionClient
    ) -> None:
        client._engine.cancel_order.return_value = None
        with pytest.raises(ValueError, match="Order not found"):
            await client.cancel_order("ord-1", "ex-ord-1")

    @pytest.mark.asyncio
    async def test_get_balances_returns_dict(
        self, client: PaperExecutionClient
    ) -> None:
        balances = await client.get_balances()
        assert "USDT" in balances
        assert isinstance(balances["USDT"], AccountBalance)
        assert balances["USDT"].free == Decimal("10000")

    def test_name(self, client: PaperExecutionClient) -> None:
        assert client.name == "paper"

    def test_mode(self, client: PaperExecutionClient) -> None:
        assert client.mode == ExecutionMode.PAPER

    @pytest.mark.asyncio
    async def test_get_order_status_raises_without_manager(
        self, client: PaperExecutionClient
    ) -> None:
        with pytest.raises(RuntimeError, match="needs order_manager"):
            await client.get_order_status("ord-1")

    @pytest.mark.asyncio
    async def test_get_order_status_returns_order(
        self, client: PaperExecutionClient
    ) -> None:
        from datetime import datetime, timezone
        from decimal import Decimal
        from crypto_trader.application.execution.base import ExecutionState
        from crypto_trader.application.execution.order_manager import OrderManager
        from crypto_trader.domain.trading.value_objects import TimeInForce

        om = OrderManager()
        now = datetime.now(timezone.utc)
        order = ExecutionOrder(
            order_id="ord-1",
            exchange_order_id="ex-1",
            exchange="binance",
            symbol="BTC/USDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.1"),
            price=None,
            stop_price=None,
            time_in_force=TimeInForce.GTC,
            state=ExecutionState.FILLED,
            filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"),
            average_fill_price=Decimal("50000"),
            cumulative_commission=Decimal("0"),
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            fills=(),
            client_order_id=None,
            strategy_id=None,
            parent_order_id=None,
            child_order_ids=(),
            created_at=now,
            updated_at=now,
            execution_latency_ms=0.0,
        )
        om.add_order(order)
        client._order_manager = om

        result = await client.get_order_status("ord-1")
        assert result.order_id == "ord-1"
        assert result.state == ExecutionState.FILLED


class TestPaperStatusMapping:
    @pytest.mark.parametrize(
        "status,expected",
        [
            (OrderStatus.PENDING, ExecutionState.PENDING),
            (OrderStatus.NEW, ExecutionState.PENDING),
            (OrderStatus.PARTIALLY_FILLED, ExecutionState.PARTIALLY_FILLED),
            (OrderStatus.FILLED, ExecutionState.FILLED),
            (OrderStatus.CANCELLED, ExecutionState.CANCELLED),
            (OrderStatus.REJECTED, ExecutionState.REJECTED),
            (OrderStatus.EXPIRED, ExecutionState.EXPIRED),
        ],
    )
    def test_maps_all_order_statuses(
        self, status: OrderStatus, expected: ExecutionState
    ) -> None:
        assert (
            PaperExecutionClient._paper_status_to_execution_state(status)
            == expected
        )

    def test_unknown_status_defaults_to_pending(self) -> None:
        class FakeStatus:
            value = "UNKNOWN"

        result = PaperExecutionClient._paper_status_to_execution_state(
            FakeStatus()
        )
        assert result == ExecutionState.PENDING


class TestSandboxExecutionClient:
    @pytest.mark.asyncio
    async def test_name_and_mode(self) -> None:
        client = SandboxExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "sandbox"
        assert client.mode == ExecutionMode.SANDBOX

    def test_name(self) -> None:
        client = SandboxExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "sandbox"

    def test_mode(self) -> None:
        client = SandboxExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX

    def test_name(self) -> None:
        client = SandboxExecutionClient(exchange_adapter=MagicMock())
        assert client.name == "sandbox"

    def test_mode(self) -> None:
        client = SandboxExecutionClient(exchange_adapter=MagicMock())
        assert client.mode == ExecutionMode.SANDBOX


class TestLiveExecutionClient:
    @pytest.mark.asyncio
    async def test_all_methods_raise_not_implemented(self) -> None:
        client = LiveExecutionClient()
        with pytest.raises(NotImplementedError):
            await client.submit_order(MagicMock())
        with pytest.raises(NotImplementedError):
            await client.cancel_order("id", "exid")
        with pytest.raises(NotImplementedError):
            await client.get_order_status("id")
        with pytest.raises(NotImplementedError):
            await client.get_balances()

    def test_name(self) -> None:
        client = LiveExecutionClient()
        assert client.name == "live"

    def test_mode(self) -> None:
        client = LiveExecutionClient()
        assert client.mode == ExecutionMode.LIVE
