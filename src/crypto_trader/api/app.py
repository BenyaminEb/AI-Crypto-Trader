"""FastAPI application factory.

Creates and configures the FastAPI application instance
with all routes, middleware, and error handlers.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from crypto_trader.api.lifespan import lifespan
from crypto_trader.api.middleware.error_handler import (
    business_rule_error_handler,
    domain_error_handler,
    entity_not_found_handler,
    general_exception_handler,
    validation_error_handler,
)
from crypto_trader.api.middleware.logging_middleware import RequestLoggingMiddleware
from crypto_trader.api.routes.account import router as account_router
from crypto_trader.api.routes.health import router as health_router
from crypto_trader.api.routes.market import router as market_router
from crypto_trader.api.routes.portfolio import router as portfolio_router
from crypto_trader.api.routes.trading import router as trading_router
from crypto_trader.api.websocket.handler import handle_websocket
from crypto_trader.config.settings import get_settings
from crypto_trader.domain.common.exceptions import (
    BusinessRuleViolationError,
    DomainError,
    EntityNotFoundError,
    DomainValidationError,
)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Production-grade crypto trading platform",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── Middleware ───────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.APP_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware)

    # ── Exception handlers ───────────────────────────────────────
    app.add_exception_handler(DomainError, domain_error_handler)
    app.add_exception_handler(EntityNotFoundError, entity_not_found_handler)
    app.add_exception_handler(DomainValidationError, validation_error_handler)
    app.add_exception_handler(BusinessRuleViolationError, business_rule_error_handler)
    app.add_exception_handler(Exception, general_exception_handler)

    # ── Routes ───────────────────────────────────────────────────
    app.include_router(health_router)
    app.include_router(market_router)
    app.include_router(trading_router)
    app.include_router(portfolio_router)
    app.include_router(account_router)

    # ── WebSocket ────────────────────────────────────────────────
    app.add_websocket_route("/ws", handle_websocket)

    return app
