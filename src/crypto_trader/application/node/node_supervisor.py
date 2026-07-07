"""Node supervisor — monitors health, heartbeat, and triggers recovery.

Runs in the background, watching for component failures and
coordinating recovery or shutdown.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from crypto_trader.application.node.base import NodeState
from crypto_trader.application.node.node_lifecycle import NodeLifecycle

logger = logging.getLogger("crypto_trader.node.supervisor")


class NodeSupervisor:
    """Supervises the trading node's health and lifecycle.

    Background loop that:
      - Checks heartbeat liveness
      - Monitors component health
      - Triggers recovery on failure
      - Escalates to shutdown on repeated failures
    """

    def __init__(
        self,
        kernel: Any,
        lifecycle: NodeLifecycle,
        session_manager: Any,
        heartbeat: Any,
        health_monitor: Any,
    ) -> None:
        self._kernel = kernel
        self._lifecycle = lifecycle
        self._session_manager = session_manager
        self._heartbeat = heartbeat
        self._health = health_monitor
        self._task: asyncio.Task[Any] | None = None
        self._running = False
        self._consecutive_failures = 0
        self._max_consecutive_failures = 3

    @property
    def is_running(self) -> bool:
        return self._running

    async def supervise(self) -> None:
        """Main supervision loop.

        Runs until stop() is called or too many consecutive
        failures occur.
        """
        self._running = True
        logger.info("Supervisor started")

        try:
            while self._running:
                await asyncio.sleep(5.0)

                if not self._running:
                    break

                # Check heartbeat
                if not self._heartbeat.is_alive:
                    logger.warning("Heartbeat not alive — checking components")
                    await self._check_components()

                # Check all health monitors
                unhealthy = self._health.get_unhealthy()
                if unhealthy:
                    logger.warning(
                        "Unhealthy components: %s", unhealthy
                    )
                    self._consecutive_failures += 1
                    await self._handle_failure(unhealthy)
                else:
                    self._consecutive_failures = 0

        except asyncio.CancelledError:
            pass
        finally:
            self._running = False
            logger.info("Supervisor stopped")

    async def recover(self, error: Exception) -> None:
        """Trigger recovery from an error."""
        logger.error("Supervisor recovery triggered: %s", error)
        self._lifecycle.set_recovering()

        try:
            # Attempt recovery: restart heartbeat, check components
            if not self._heartbeat.is_alive:
                await self._heartbeat.start()

            await self._check_components()

            # If everything looks good, transition back to running
            self._lifecycle._transition(NodeState.RUNNING)
            self._lifecycle.context.state = NodeState.RUNNING
            logger.info("Recovery successful")
        except Exception as recovery_error:
            logger.exception("Recovery failed: %s", recovery_error)
            self._lifecycle.set_error()

    async def shutdown(self) -> None:
        """Graceful shutdown of all supervised components."""
        logger.info("Supervisor shutting down")
        self._running = False

        try:
            await self._kernel.stop()
        except Exception:
            logger.exception("Error stopping kernel during shutdown")

        try:
            await self._heartbeat.stop()
        except Exception:
            logger.exception("Error stopping heartbeat during shutdown")

        try:
            await self._lifecycle.stop()
        except Exception:
            logger.exception("Error stopping lifecycle during shutdown")

        logger.info("Supervisor shutdown complete")

    async def _check_components(self) -> None:
        """Check all components and log their health."""
        checks = self._health.check_all()
        for name, status in checks.items():
            if status.get("status") != "healthy":
                logger.warning(
                    "Component %s unhealthy: %s",
                    name, status.get("error", "unknown"),
                )

    async def _handle_failure(
        self, unhealthy: list[str]
    ) -> None:
        """Handle component failure.

        If consecutive failures exceed threshold, escalate to shutdown.
        Otherwise attempt recovery.
        """
        if (
            self._consecutive_failures
            >= self._max_consecutive_failures
        ):
            logger.critical(
                "Too many consecutive failures (%d) — shutting down",
                self._consecutive_failures,
            )
            await self.shutdown()
        else:
            logger.info(
                "Attempting recovery from unhealthy components: %s",
                unhealthy,
            )
            self._lifecycle.set_recovering()
