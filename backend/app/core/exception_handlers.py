"""Global exception handlers."""

import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import (
    AppError, DatabaseUnavailableError, InvalidAIResponseError, AIResponseValidationError,
)
from app.core.validation_diagnostics import request_schema_fields, safe_validation_errors

logger = logging.getLogger(__name__)


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    """Return standardized error responses for application exceptions."""
    ai_validation = isinstance(exc, (InvalidAIResponseError, AIResponseValidationError))
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": "The stylist could not complete this response. Please try again." if ai_validation else exc.message,
                "details": {} if ai_validation else exc.details,
            }
        },
    )


async def validation_error_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Return standardized validation error responses."""
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "details": {"errors": safe_validation_errors(
                    exc.errors(), request_schema_fields(_request),
                )},
            }
        },
    )


async def database_error_handler(
    _request: Request,
    exc: DBAPIError,
) -> JSONResponse:
    """Return a stable 503 instead of a 500 stack trace for database outages."""
    logger.error("Database request failed type=%s", type(exc).__name__)
    error = DatabaseUnavailableError()
    return JSONResponse(
        status_code=error.status_code,
        content={
            "error": {
                "code": error.code,
                "message": error.message,
                "details": error.details,
            }
        },
    )


async def http_exception_handler(
    _request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Return standardized HTTP error responses."""
    if exc.status_code == 401:
        return JSONResponse(
            status_code=401,
            content={
                "error": {
                    "code": "INVALID_TOKEN",
                    "message": "Could not validate credentials.",
                    "details": {},
                }
            },
        )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "HTTP_ERROR",
                "message": str(exc.detail),
                "details": {},
            }
        },
    )


async def unexpected_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """Keep unhandled failures machine-readable without reflecting exception data."""
    return JSONResponse(status_code=500, content={
        "error": {"code": "INTERNAL_SERVER_ERROR",
                  "message": "Our servers are temporarily unavailable. Please try again shortly.",
                  "details": {}},
    })
