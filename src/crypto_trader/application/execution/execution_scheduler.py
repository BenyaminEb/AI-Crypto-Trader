"""Execution scheduler — periodic tasks for order reconciliation and monitoring.

Runs background tasks:
  - reconcile_orders: Sync order state with exchange/paper engine
  - check_open_orders: Watch for stuck or expired orders
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger("crypto_trader.execution.scheduler")


class ExecutionScheduler:
    """Background task runner for periodic execution housekeeping."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine
        self._reconcile_task: asyncio.Task[Any] | None = None
        self._check_task: asyncio.Task[Any] | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def reconcile_orders(
        self, interval_seconds: int = 60
    ) -> None:
        """Periodically reconcile order states with backend.

        Runs until stop_all() is called.
        """
        logger.info(
            "Order reconciliation started (interval=%ds)",
            interval_seconds,
        )
        while self._running:
            try:
                await asyncio.sleep(interval_seconds)
                if not self._running:
                    break
                await self._reconcile()
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Order reconciliation failed")
        logger.info("Order reconciliation stopped")

    async def check_open_orders(
        self, interval_seconds: int = 30
    ) -> None:
        """Periodically check for stuck or expired open orders.

        Runs until stop_all() is called.
        """
        logger.info(
            "Open order check started (interval=%ds)",
            interval_seconds,
        )
        while self._running:
            try:
                await asyncio.sleep(interval_seconds)
                if not self._running:
                    break
                await self._check_open_orders()
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Open order check failed")
        logger.info("Open order check stopped")

    async def start(self) -> None:
        """Start all background tasks."""
        if self._running:
            logger.warning("Scheduler already running")
            return
        self._running = True
        self._reconcile_task = asyncio.create_task(
            self.reconcile_orders()
        )
        self._check_task = asyncio.create_task(
            self.check_open_orders()
        )
        logger.info("Execution scheduler started")

    async def stop_all(self) -> None:
        """Stop all background tasks and wait for completion."""
        self._running = False

        if self._reconcile_task is not None:
            self._reconcile_task.cancel()
            try:
                await self._reconcile_task
            except asyncio.CancelledError:
                pass
            self._reconcile_task = None

        if self._check_task is not None:
            self._check_task.cancel()
            try:
                await self._check_task
            except asyncio.CancelledError:
                pass
            self._check_task = None

        logger.info("Execution scheduler stopped")

    async def _reconcile(self) -> None:
        """Reconcile tracked orders with backend state.

        Calls the engine's reconciliation hook if available.
        """
        if hasattr(self._engine, "reconcile"):
            try:
                await self._engine.reconcile()  # type: ignore[union-attr]
            except NotImplementedError:
                pass

    async def _check_open_orders(self) -> None:
        """Check open orders for staleness or expiry.

        Logs warnings for orders open beyond expected duration.
        """
        if not hasattr(self._engine, "order_manager"):
            return

        order_mgr = self._engine.order_manager  # type: ignore[union-attr]
        open_orders = order_mgr.get_open_orders()
        for order in open_orders:
            age = (order.updated_at - order.created_at).total_seconds()
            if age > 3600:  # 1 hour threshold
                logger.warning(
                    "Order %s open for %.0fs — review needed",
                    order.order_id, age,
                )
