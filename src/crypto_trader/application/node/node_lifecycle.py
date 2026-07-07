"""Node lifecycle — start, stop, pause, resume.

Manages state transitions and context updates for the trading node.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from crypto_trader.application.node.base import (
    NodeConfiguration,
    NodeContext,
    NodeState,
)
from crypto_trader.application.node.node_state import NodeStateMachine

logger = logging.getLogger("crypto_trader.node.lifecycle")


class NodeLifecycle:
    """Controls the trading node lifecycle.

    Wraps NodeStateMachine with async start/stop/pause/resume
    operations and context tracking.
    """

    def __init__(self, config: NodeConfiguration) -> None:
        self._config = config
        self._context = NodeContext(
            node_id=config.node_id,
            environment=config.environment,
        )
        self._state_machine = NodeStateMachine
        self._state = NodeState.STOPPED

    @property
    def state(self) -> NodeState:
        return self._state

    @property
    def context(self) -> NodeContext:
        return self._context

    @property
    def config(self) -> NodeConfiguration:
        return self._config

    async def start(self) -> NodeContext:
        """Transition to STARTING then RUNNING."""
        self._transition(NodeState.STARTING)

        now = datetime.now(timezone.utc)
        self._context.started_at = now
        self._context.state = NodeState.RUNNING
        self._context.uptime_seconds = 0.0
        self._context.total_errors = 0

        self._transition(NodeState.RUNNING)
        logger.info(
            "Node %s started in %s mode",
            self._config.node_id,
            self._config.environment.value,
        )
        return self._context

    async def stop(self) -> NodeContext:
        """Transition to STOPPING then STOPPED."""
        self._transition(NodeState.STOPPING)

        now = datetime.now(timezone.utc)
        self._context.stopped_at = now
        if self._context.started_at:
            self._context.uptime_seconds = (
                now - self._context.started_at
            ).total_seconds()
        self._context.state = NodeState.STOPPED

        self._state = NodeState.STOPPED
        logger.info("Node %s stopped", self._config.node_id)
        return self._context

    async def pause(self) -> NodeContext:
        """Pause the node (RUNNING -> STOPPING -> STOPPED)."""
        return await self.stop()

    async def resume(self) -> NodeContext:
        """Resume from STOPPED -> STARTING -> RUNNING."""
        return await self.start()

    def set_error(self) -> None:
        """Transition to ERROR state."""
        self._transition(NodeState.ERROR)
        self._context.state = NodeState.ERROR
        self._context.total_errors += 1
        logger.error("Node %s entered ERROR state", self._config.node_id)

    def set_recovering(self) -> None:
        """Transition to RECOVERING state."""
        self._transition(NodeState.RECOVERING)
        self._context.state = NodeState.RECOVERING
        logger.info(
            "Node %s entering RECOVERING state",
            self._config.node_id,
        )

    def _transition(self, target: NodeState) -> None:
        """Validate and apply state transition."""
        self._state_machine.assert_transition(self._state, target)
        self._state = target
        self._context.state = target
