"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
import re

from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.ai.routers.conversations import router as conversations_router
from app.api.calendar_entries import router as calendar_entries_router
from app.api.calendar_events import router as calendar_events_router
from app.api.auth import router as auth_router
from app.api.categories import router as categories_router
from app.api.batch_upload import router as batch_upload_router
from app.api.clothing_items import router as clothing_items_router
from app.api.outfits import router as outfits_router
from app.api.recommendations import router as recommendations_router
from app.api.uploads import router as uploads_router
from app.api.weather import router as weather_router
from app.api.wardrobe_analytics import router as wardrobe_analytics_router
from app.config.settings import settings
from app.utils.clothing_item_image_storage import get_uploads_root
from app.core.exception_handlers import (
    app_error_handler,
    database_error_handler,
    http_exception_handler,
    validation_error_handler,
    unexpected_error_handler,
)
from app.core.exceptions import AppError
from app.core.health import get_health_payload
from app.core.logging import setup_logging
from app.ai.gateway.ollama_gateway import warmup_ollama
from app.database.database import engine, warmup_database_connection
from app.schemas.health import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle."""
    setup_logging(settings.log_level)
    if not warmup_database_connection():
        logging.getLogger("app.database").warning(
            "Database warmup failed. PostgreSQL may still be starting; "
            "wait a moment and try register/login again."
        )
    if not warmup_ollama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        keep_alive=settings.ollama_keep_alive,
    ):
        logging.getLogger("app.ai").warning(
            "Ollama warmup failed. The first stylist reply may take longer."
        )
    yield
    engine.dispose()


class _RedactTokenFilter(logging.Filter):
    """Keep scoped ?token= values out of access logs (uvicorn logs full paths)."""

    _pattern = re.compile(r"token=[^&\s\"']+")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                self._pattern.sub("token=REDACTED", arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True


logging.getLogger("uvicorn.access").addFilter(_RedactTokenFilter())

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
    # API docs are only exposed in debug mode, never on a production deployment.
    docs_url="/docs" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)

app.add_exception_handler(Exception, unexpected_error_handler)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(DBAPIError, database_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)

app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(categories_router, prefix=settings.api_v1_prefix)
app.include_router(batch_upload_router, prefix=settings.api_v1_prefix)
app.include_router(clothing_items_router, prefix=settings.api_v1_prefix)
app.include_router(outfits_router, prefix=settings.api_v1_prefix)
app.include_router(recommendations_router, prefix=settings.api_v1_prefix)
app.include_router(wardrobe_analytics_router, prefix=settings.api_v1_prefix)
app.include_router(calendar_entries_router, prefix=settings.api_v1_prefix)
app.include_router(calendar_events_router, prefix=settings.api_v1_prefix)
app.include_router(weather_router, prefix=settings.api_v1_prefix)
app.include_router(conversations_router, prefix=settings.api_v1_prefix)
app.include_router(uploads_router)

# Closure routing stamp: 2026-09-25-closure-2

uploads_directory = get_uploads_root()
uploads_directory.mkdir(parents=True, exist_ok=True)


@app.get(
    f"{settings.api_v1_prefix}/health",
    response_model=HealthResponse,
    tags=["health"],
    summary="Check backend server and database connectivity",
)
async def health_check() -> HealthResponse | JSONResponse:
    """Return service health and database connectivity status."""
    payload = get_health_payload()
    response = HealthResponse(**payload)

    if payload["status"] != "healthy":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=response.model_dump(),
        )

    return response
