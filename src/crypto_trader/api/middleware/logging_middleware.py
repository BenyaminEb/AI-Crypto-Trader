"""Request logging middleware.

Logs all incoming HTTP requests with timing information.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("crypto_trader.api")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that logs all HTTP requests."""

    async def dispatch(
        self,
        request: Request,
        call_next: Any,
    ) -> Response:
        start_time = time.monotonic()

        response = await call_next(request)

        elapsed_ms = (time.monotonic() - start_time) * 1000
        logger.info(
            "%s %s %d %.1fms",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )

        return response
