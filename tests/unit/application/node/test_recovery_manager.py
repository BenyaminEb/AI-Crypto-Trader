"""Tests for RecoveryManager."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.execution.base import (
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.application.node.recovery_manager import (
    RecoveryManager,
)


class TestRecoveryManager:
    @pytest_asyncio.fixture
    async def recovery(self) -> RecoveryManager:
        engine = AsyncMock()
        engine.get_order_status.return_value = None

        order_mgr = MagicMock()
        order_mgr.get_open_orders.return_value = ()
        order_mgr.get_all_orders.return_value = ()

        pos_mgr = MagicMock()
        pos_mgr.get_position.return_value = None

        return RecoveryManager(engine, pos_mgr, order_mgr)

    @pytest.mark.asyncio
    async def test_recover_orders_empty(self, recovery: RecoveryManager) -> None:
        count = await recovery.recover_orders()
        assert count == 0

    @pytest.mark.asyncio
    async def test_recover_positions_empty(
        self, recovery: RecoveryManager
    ) -> None:
        count = await recovery.recover_positions()
        assert count == 0

    @pytest.mark.asyncio
    async def test_reconcile_returns_counts(
        self, recovery: RecoveryManager
    ) -> None:
        result = await recovery.reconcile()
        assert "orders_recovered" in result
        assert "positions_recovered" in result
        assert result["orders_recovered"] == 0
        assert result["positions_recovered"] == 0

    @pytest.mark.asyncio
    async def test_recover_orders_with_no_router(self) -> None:
        engine = MagicMock()  # Not AsyncMock, no _router
        order_mgr = MagicMock()
        order_mgr.get_open_orders.return_value = ()
        pos_mgr = MagicMock()

        recovery = RecoveryManager(engine, pos_mgr, order_mgr)
        count = await recovery.recover_orders()
        assert count == 0

    @pytest.mark.asyncio
    async def test_recover_positions_from_filled_orders(self) -> None:
        ts = MagicMock()
        filled_order = MagicMock(
            spec=ExecutionOrder,
            order_id="ord-1",
            symbol="BTC/USDT",
            exchange="binance",
            side=MagicMock(value="BUY"),
            state=MagicMock(value="FILLED"),
            filled_quantity=Decimal("0.5"),
            average_fill_price=Decimal("50000"),
            price=Decimal("50000"),
        )
        engine = MagicMock()
        order_mgr = MagicMock()
        order_mgr.get_all_orders.return_value = [filled_order]
        pos_mgr = MagicMock()
        pos_mgr.get_position.return_value = None

        recovery = RecoveryManager(engine, pos_mgr, order_mgr)
        count = await recovery.recover_positions()
        assert count == 1
        pos_mgr.open_position.assert_called_once()

    @pytest.mark.asyncio
    async def test_recover_positions_skips_existing(self) -> None:
        filled_order = MagicMock(
            spec=ExecutionOrder,
            order_id="ord-1",
            symbol="BTC/USDT",
            exchange="binance",
            side=MagicMock(value="BUY"),
            state=MagicMock(value="FILLED"),
            filled_quantity=Decimal("0.5"),
            average_fill_price=Decimal("50000"),
            price=Decimal("50000"),
        )
        engine = MagicMock()
        order_mgr = MagicMock()
        order_mgr.get_all_orders.return_value = [filled_order]
        pos_mgr = MagicMock()
        pos_mgr.get_position.return_value = MagicMock()  # exists

        recovery = RecoveryManager(engine, pos_mgr, order_mgr)
        count = await recovery.recover_positions()
        assert count == 0
        pos_mgr.open_position.assert_not_called()
