"""TradingNode — top-level entry point for the trading system.

Composes the kernel, lifecycle, supervisor, and configuration
into a single start/stop/restart interface.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from ulid import ULID

from crypto_trader.application.node.base import (
    EnvironmentMode,
    NodeConfiguration,
    NodeContext,
    NodeState,
)
from crypto_trader.application.node.node_lifecycle import NodeLifecycle

logger = logging.getLogger("crypto_trader.node.engine")


class TradingNode:
    """Top-level trading node.

    Entry point for running a complete trading instance. Wires
    together kernel, lifecycle, supervisor, and monitoring.

    Usage:
        node = TradingNode(config, kernel, supervisor, lifecycle)
        await node.start()
        # ... time passes ...
        await node.stop()
    """

    def __init__(
        self,
        config: NodeConfiguration,
        kernel: Any,
        supervisor: Any,
        lifecycle: NodeLifecycle,
    ) -> None:
        self._config = config
        self._kernel = kernel
        self._supervisor = supervisor
        self._lifecycle = lifecycle

    @property
    def state(self) -> NodeState:
        return self._lifecycle.state

    @property
    def context(self) -> NodeContext:
        return self._lifecycle.context

    @property
    def config(self) -> NodeConfiguration:
        return self._config

    @property
    def kernel(self) -> Any:
        return self._kernel

    async def start(self) -> None:
        """Start the trading node.

        Flow:
          1. Lifecycle -> STARTING
          2. Start supervisor (background)
          3. Start kernel (main loop)
          4. Lifecycle -> RUNNING
        """
        logger.info(
            "Starting trading node %s in %s mode",
            self._config.node_id,
            self._config.environment.value,
        )

        # 1. Lifecycle transition
        await self._lifecycle.start()

        # 2. Start supervisor background task
        supervisor_task = asyncio.create_task(
            self._supervisor.supervise()
        )

        # 3. Start kernel (main loop)
        try:
            await self._kernel.run()
        except asyncio.CancelledError:
            logger.info("Kernel cancelled — stopping node")

        # 4. Cleanup supervisor when kernel exits
        supervisor_task.cancel()
        try:
            await supervisor_task
        except asyncio.CancelledError:
            pass

        logger.info("Trading node %s stopped", self._config.node_id)

    async def stop(self) -> None:
        """Stop the trading node gracefully."""
        logger.info("Stopping trading node %s", self._config.node_id)

        # Stop kernel first
        await self._kernel.stop()

        # Shutdown supervisor
        await self._supervisor.shutdown()

        # Transition lifecycle
        await self._lifecycle.stop()

        logger.info("Trading node %s stopped", self._config.node_id)

    async def restart(self) -> None:
        """Restart the trading node."""
        logger.info("Restarting trading node %s", self._config.node_id)
        await self.stop()
        await self.start()

    def status(self) -> dict[str, Any]:
        """Return node status as a dict for monitoring."""
        ctx = self._lifecycle.context
        return {
            "node_id": self._config.node_id,
            "environment": self._config.environment.value,
            "exchange": self._config.exchange,
            "symbols": list(self._config.symbols),
            "strategies": list(self._config.strategies),
            "state": self._lifecycle.state.value,
            "started_at": ctx.started_at.isoformat()
            if ctx.started_at
            else None,
            "stopped_at": ctx.stopped_at.isoformat()
            if ctx.stopped_at
            else None,
            "uptime_seconds": ctx.uptime_seconds,
            "total_signals_processed": ctx.total_signals_processed,
            "total_orders_submitted": ctx.total_orders_submitted,
            "total_errors": ctx.total_errors,
        }
