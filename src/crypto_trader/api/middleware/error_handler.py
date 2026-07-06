"""Global exception handlers for FastAPI.

Maps domain exceptions to appropriate HTTP responses.
"""

from __future__ import annotations

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from crypto_trader.domain.common.exceptions import (
    BusinessRuleViolationError,
    DomainError,
    EntityNotFoundError,
    DomainValidationError,
)

logger = logging.getLogger("crypto_trader.api")


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    """Handle domain-level errors."""
    logger.warning("Domain error: %s (code=%s)", exc, exc.code)
    return JSONResponse(
        status_code=400,
        content={
            "error": exc.code or "DOMAIN_ERROR",
            "message": str(exc),
        },
    )


async def entity_not_found_handler(
    request: Request,
    exc: EntityNotFoundError,
) -> JSONResponse:
    """Handle entity not found errors."""
    return JSONResponse(
        status_code=404,
        content={
            "error": "NOT_FOUND",
            "message": str(exc),
        },
    )


async def validation_error_handler(
    request: Request,
    exc: DomainValidationError,
) -> JSONResponse:
    """Handle domain validation errors."""
    return JSONResponse(
        status_code=422,
        content={
            "error": "VALIDATION_ERROR",
            "message": str(exc),
            "field": exc.field,
        },
    )


async def business_rule_error_handler(
    request: Request,
    exc: BusinessRuleViolationError,
) -> JSONResponse:
    """Handle business rule violations."""
    return JSONResponse(
        status_code=409,
        content={
            "error": "BUSINESS_RULE_VIOLATION",
            "message": str(exc),
        },
    )


async def general_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected exceptions."""
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
        },
    )
