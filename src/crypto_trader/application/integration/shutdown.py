"""GracefulShutdown — cleanly stops all subsystems.

Flushes pending data, cancels tasks, closes connections.
No business logic — only lifecycle.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger("crypto_trader.integration.shutdown")


class GracefulShutdown:
    """Coordinates clean shutdown of all runtime subsystems.

    Each step is optional — missing subsystems are skipped.
    Failures are logged but do not block the next step.
    """

    def __init__(self) -> None:
        self._steps: list[tuple[str, Any]] = []

    def register(self, name: str, subsystem: Any) -> None:
        """Register a subsystem for shutdown."""
        self._steps.append((name, subsystem))

    async def shutdown(self) -> dict[str, str]:
        """Run all registered shutdown steps in order."""
        results: dict[str, str] = {}

        for name, subsystem in self._steps:
            try:
                if hasattr(subsystem, "stop") and callable(subsystem.stop):
                    maybe_await = subsystem.stop()
                    if asyncio.iscoroutine(maybe_await):
                        await maybe_await
                    results[name] = "stopped"
                elif hasattr(subsystem, "close") and callable(subsystem.close):
                    maybe_await = subsystem.close()
                    if asyncio.iscoroutine(maybe_await):
                        await maybe_await
                    results[name] = "closed"
                else:
                    results[name] = "skipped (no stop/close)"
            except Exception as e:
                logger.warning("Shutdown error for %s: %s", name, e)
                results[name] = f"error: {e}"

        logger.info("Shutdown complete: %s", results)
        return results
