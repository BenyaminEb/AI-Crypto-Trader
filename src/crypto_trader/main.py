"""Application entry point.

Creates the FastAPI application via the factory
and provides the ASGI entry point for uvicorn.
"""

from __future__ import annotations

from crypto_trader.api.app import create_app

app = create_app()
