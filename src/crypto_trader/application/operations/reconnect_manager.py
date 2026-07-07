"""Reconnect manager — exponential backoff reconnection for unreliable connections."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

logger = logging.getLogger("crypto_trader.operations.reconnect")


class ReconnectManager:
    """Manages reconnection with exponential backoff.

    Args:
        max_retries: Max reconnection attempts before giving up.
        base_delay: Initial delay between retries (seconds).
        max_delay: Max delay between retries (seconds).
    """

    def __init__(
        self,
        max_retries: int = 5,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
    ) -> None:
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._max_delay = max_delay
        self._retry_count: int = 0

    async def execute(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Execute fn with reconnection on failure.

        Each failure triggers an exponential backoff delay.
        After max_retries failures, the last exception is re-raised.
        """
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                result = await fn(*args, **kwargs)
                self._retry_count = attempt
                return result
            except Exception as e:
                last_exc = e
                if attempt < self._max_retries:
                    delay = min(
                        self._base_delay * (2**attempt), self._max_delay
                    )
                    logger.warning(
                        "Reconnect attempt %d/%d failed. Retrying in %.1fs: %s",
                        attempt + 1,
                        self._max_retries,
                        delay,
                        e,
                    )
                    await asyncio.sleep(delay)

        self._retry_count = self._max_retries
        raise last_exc  # type: ignore[misc]

    def reset(self) -> None:
        """Reset retry count to zero."""
        self._retry_count = 0

    @property
    def retry_count(self) -> int:
        """Number of retries performed in the last execute cycle."""
        return self._retry_count
