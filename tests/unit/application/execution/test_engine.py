"""Tests for ExecutionEngine."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from crypto_trader.application.execution.base import (
    AccountBalance,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.application.execution.engine import ExecutionEngine
from crypto_trader.application.execution.execution_session import (
    ExecutionSession,
)
from crypto_trader.application.strategy.base import (
    Signal,
    TradingDecision,
    SignalConfidence,
)


def _make_order(
    order_id: str = "ord-1",
    state: ExecutionState = ExecutionState.PENDING,
    filled_qty: Decimal = Decimal("0"),
    symbol: str = "BTC/USDT",
    exchange: str = "binance",
) -> ExecutionOrder:
    from datetime import datetime, timezone
    ts = datetime.now(timezone.utc)
    return ExecutionOrder(
        order_id=order_id,
        exchange_order_id="ex-" + order_id,
        exchange=exchange,
        symbol=symbol,
        side="BUY",
        order_type="MARKET",
        quantity=Decimal("0.1"),
        price=None,
        stop_price=None,
        time_in_force="GTC",
        state=state,
        filled_quantity=filled_qty,
        remaining_quantity=Decimal("0.1") - filled_qty,
        average_fill_price=Decimal("50000") if filled_qty > 0 else None,
        cumulative_commission=Decimal("0"),
        realized_pnl=Decimal("0"),
        unrealized_pnl=Decimal("0"),
        fills=(),
        client_order_id=None,
        strategy_id=None,
        parent_order_id=None,
        child_order_ids=(),
        created_at=ts,
        updated_at=ts,
        execution_latency_ms=0.0,
    )


class TestExecutionEngine:
    @pytest_asyncio.fixture
    async def engine(self) -> ExecutionEngine:
        mock_client = AsyncMock()
        mock_client.submit_order.return_value = _make_order(
            "ord-1", ExecutionState.PENDING, Decimal("0")
        )
        mock_client.get_balances.return_value = {}

        router = MagicMock()
        router.get_client.return_value = mock_client

        order_mgr = MagicMock()
        order_mgr.get_order.return_value = _make_order(
            "ord-1", ExecutionState.ACKNOWLEDGED
        )
        order_mgr.get_order_count.return_value = 0
        order_mgr.get_fill_count.return_value = 0

        pos_mgr = MagicMock()
        pos_mgr.get_all_positions.return_value = []

        return ExecutionEngine(
            router=router,
            order_manager=order_mgr,
            position_manager=pos_mgr,
        )

    @pytest.mark.asyncio
    async def test_execute_signal_creates_command_through_pipeline(
        self, engine: ExecutionEngine
    ) -> None:
        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            quantity=Decimal("0.1"),
            price=Decimal("50000"),
        )
        result = await engine.execute_signal(signal)
        assert result is not None
        assert result.order_id == "ord-1"

    @pytest.mark.asyncio
    async def test_cancel_order_delegates_correctly(
        self, engine: ExecutionEngine
    ) -> None:
        result = await engine.cancel_order("ord-1")
        assert result is not None

    @pytest.mark.asyncio
    async def test_get_position_queries_position_manager(
        self, engine: ExecutionEngine
    ) -> None:
        result = await engine.get_position("BTC/USDT", "binance")
        engine._position_manager.get_position.assert_called_once_with(
            "BTC/USDT", "binance"
        )

    @pytest.mark.asyncio
    async def test_get_balances_queries_client(
        self, engine: ExecutionEngine
    ) -> None:
        result = await engine.get_balances()
        engine._router.get_client.assert_called()

    def test_create_session(self, engine: ExecutionEngine) -> None:
        session = engine.create_session("binance", ExecutionMode.PAPER)
        assert isinstance(session, ExecutionSession)
        assert session.exchange == "binance"

    def test_get_session(self, engine: ExecutionEngine) -> None:
        session = engine.create_session("binance", ExecutionMode.PAPER)
        got = engine.get_session(session.session_id)
        assert got is session

    def test_list_sessions(self, engine: ExecutionEngine) -> None:
        engine.create_session("binance", ExecutionMode.PAPER)
        engine.create_session("kraken", ExecutionMode.SANDBOX)
        assert len(engine.list_sessions()) == 2

    def test_status(self, engine: ExecutionEngine) -> None:
        status = engine.status()
        assert "order_count" in status
        assert "fill_count" in status
        assert "open_positions" in status
        assert "session_count" in status
        assert "metrics" in status

    @pytest.mark.asyncio
    async def test_execute_signal_with_filled_order_updates_position(
        self
    ) -> None:
        mock_client = AsyncMock()
        from crypto_trader.domain.trading.value_objects import OrderSide
        from datetime import datetime, timezone
        ts = datetime.now(timezone.utc)
        filled_order = ExecutionOrder(
            order_id="ord-2",
            exchange_order_id="ex-ord-2",
            exchange="binance",
            symbol="BTC/USDT",
            side=OrderSide.BUY,
            order_type="MARKET",
            quantity=Decimal("0.1"),
            price=Decimal("50000"),
            stop_price=None,
            time_in_force="GTC",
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
            created_at=ts,
            updated_at=ts,
            execution_latency_ms=0.0,
        )
        mock_client.submit_order.return_value = filled_order

        router = MagicMock()
        router.get_client.return_value = mock_client

        order_mgr = MagicMock()

        pos_mgr = MagicMock()
        pos_mgr.get_position.return_value = None

        eng = ExecutionEngine(
            router=router,
            order_manager=order_mgr,
            position_manager=pos_mgr,
        )

        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            quantity=Decimal("0.1"),
            price=Decimal("50000"),
        )
        await eng.execute_signal(signal)
        pos_mgr.open_position.assert_called_once()
