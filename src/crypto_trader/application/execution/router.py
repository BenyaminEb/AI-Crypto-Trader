"""Execution router — maps ExecutionMode to client instance.

Decouples execution engine from client selection. Routes can be
changed at runtime without restarting the engine.
"""

from __future__ import annotations

import logging

from crypto_trader.application.execution.base import (
    ExecutionCommand,
    ExecutionMode,
    ExecutionOrder,
)
from crypto_trader.application.execution.execution_client import (
    BaseExecutionClient,
    ExecutionClientFactory,
)

logger = logging.getLogger("crypto_trader.execution.router")


class ExecutionRouter:
    """Routes execution commands to the correct client by mode.

    Maintains a mode -> client_name mapping. Engine calls route()
    which dispatches to the appropriate client.
    """

    def __init__(self, factory: ExecutionClientFactory) -> None:
        self._factory = factory
        self._routes: dict[ExecutionMode, str] = {}
        self._client_cache: dict[str, BaseExecutionClient] = {}

    def set_route(self, mode: ExecutionMode, client_name: str) -> None:
        """Set which client handles a given mode."""
        self._routes[mode] = client_name
        # Drop cached instance so next call re-creates
        self._client_cache.pop(mode.value, None)
        logger.debug(
            "Route set: %s -> %s", mode.value, client_name
        )

    def get_client(self, mode: ExecutionMode) -> BaseExecutionClient:
        """Get (or create) the client for a given mode."""
        client_name = self._routes.get(mode)
        if client_name is None:
            raise ValueError(
                f"No route configured for mode: {mode.value}"
            )

        cached = self._client_cache.get(client_name)
        if cached is not None:
            return cached

        client = self._factory.create(client_name)
        self._client_cache[client_name] = client
        return client

    async def route(self, cmd: ExecutionCommand) -> ExecutionOrder:
        """Route a command to the appropriate client.

        Uses the command's caller context; looks up mode from route table.
        Default mode is PAPER.
        """
        mode = getattr(cmd, "_execution_mode", ExecutionMode.PAPER)
        client = self.get_client(mode)
        logger.debug(
            "Routing command %s via %s client",
            cmd.command_id, client.name,
        )
        return await client.submit_order(cmd)

    def clear_cache(self) -> None:
        """Drop all cached client instances."""
        self._client_cache.clear()
