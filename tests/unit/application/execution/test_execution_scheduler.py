"""Tests for ExecutionScheduler."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from crypto_trader.application.execution.execution_scheduler import (
    ExecutionScheduler,
)


class TestExecutionScheduler:
    @pytest_asyncio.fixture
    async def scheduler(self) -> ExecutionScheduler:
        engine = MagicMock()
        engine.reconcile = AsyncMock()
        engine.order_manager = MagicMock()
        engine.order_manager.get_open_orders.return_value = ()
        return ExecutionScheduler(engine)

    @pytest.mark.asyncio
    async def test_start_stop_lifecycle(self, scheduler: ExecutionScheduler) -> None:
        assert not scheduler.is_running
        await scheduler.start()
        assert scheduler.is_running
        await scheduler.stop_all()
        assert not scheduler.is_running

    @pytest.mark.asyncio
    async def test_start_twice_does_not_crash(
        self, scheduler: ExecutionScheduler
    ) -> None:
        await scheduler.start()
        await scheduler.start()  # should log warning, not error
        assert scheduler.is_running
        await scheduler.stop_all()

    @pytest.mark.asyncio
    async def test_stop_all_cancels_tasks(
        self, scheduler: ExecutionScheduler
    ) -> None:
        await scheduler.start()
        assert scheduler._reconcile_task is not None
        assert scheduler._check_task is not None
        await scheduler.stop_all()
        assert scheduler._reconcile_task is None
        assert scheduler._check_task is None

    @pytest.mark.asyncio
    async def test_reconcile_orders_with_reconcile_method(
        self, scheduler: ExecutionScheduler
    ) -> None:
        # Direct test of _reconcile
        await scheduler._reconcile()
        scheduler._engine.reconcile.assert_called_once()

    @pytest.mark.asyncio
    async def test_reconcile_no_reconcile_method(self) -> None:
        engine = MagicMock(spec=[])
        engine.order_manager = MagicMock()
        scheduler = ExecutionScheduler(engine)
        # Should not raise
        await scheduler._reconcile()

    @pytest.mark.asyncio
    async def test_check_open_orders_no_orders(
        self, scheduler: ExecutionScheduler
    ) -> None:
        # Should not raise with empty orders
        await scheduler._check_open_orders()

    @pytest.mark.asyncio
    async def test_check_open_orders_with_old_order(self) -> None:
        from datetime import datetime, timedelta, timezone

        engine = MagicMock()
        old_order = MagicMock()
        old_order.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
        old_order.updated_at = datetime.now(timezone.utc)
        old_order.order_id = "old-1"
        engine.order_manager.get_open_orders.return_value = [old_order]

        scheduler = ExecutionScheduler(engine)
        # Should log warning but not raise
        await scheduler._check_open_orders()

    @pytest.mark.asyncio
    async def test_reconcile_handles_not_implemented(self) -> None:
        engine = MagicMock()
        engine.reconcile = AsyncMock()
        engine.reconcile.side_effect = NotImplementedError()

        scheduler = ExecutionScheduler(engine)
        # Should not raise
        await scheduler._reconcile()

    @pytest.mark.asyncio
    async def test_check_open_orders_no_order_manager(self) -> None:
        engine = MagicMock()
        # No order_manager attribute
        del engine.order_manager

        from crypto_trader.application.execution.execution_scheduler import (
            ExecutionScheduler,
        )
        scheduler = ExecutionScheduler(engine)
        # Should not raise
        await scheduler._check_open_orders()
