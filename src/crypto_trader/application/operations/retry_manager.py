"""Retry manager — exponential backoff for transient failures."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

logger = logging.getLogger("crypto_trader.operations.retry")


class RetryManager:
    """Retries a callable with exponential backoff on failure.

    Args:
        max_retries: Max retry attempts.
        base_delay: Initial delay (seconds).
        max_delay: Maximum delay (seconds).
    """

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 0.5,
        max_delay: float = 30.0,
    ) -> None:
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._max_delay = max_delay

    async def execute(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Execute fn with retries on exception.

        After exhausting retries, the last exception is re-raised.
        """
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await fn(*args, **kwargs)
            except Exception as e:
                last_exc = e
                if attempt < self._max_retries:
                    delay = min(
                        self._base_delay * (2**attempt), self._max_delay
                    )
                    logger.debug(
                        "Retry %d/%d failed. Retrying in %.1fs: %s",
                        attempt + 1,
                        self._max_retries,
                        delay,
                        e,
                    )
                    await asyncio.sleep(delay)

        raise last_exc  # type: ignore[misc]
