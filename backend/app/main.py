
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.ai.gemini import IntelligenceError
from app.api.router import router
from app.core.config import Settings
from app.core.exceptions import error_response, http_error, validation_error
from app.core.logging import configure_logging
from app.core.requests import request_context
from app.db.session import build_engine, session_factory
from app.storage.local import LocalFileStore

logger = logging.getLogger("recallai.app")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    settings: Settings = application.state.settings
    configure_logging(settings.debug and settings.app_env != "production")
    logger.info("API started environment=%s", settings.app_env)

    try:
        yield
    finally:
        logger.info("API stopped")
        if application.state.engine is not None:
            application.state.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    application = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="RecallAI document intelligence API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    @application.get("/", tags=["Root"])
    async def root(request: Request):
        current_settings: Settings = request.app.state.settings
        return {
            "application": current_settings.app_name,
            "status": "running",
            "environment": current_settings.app_env,
            "docs": "/docs",
            "health": f"{current_settings.api_prefix}/health/live",
        }

    @application.exception_handler(IntelligenceError)
    async def ai_error(request, exc):
        return error_response(
            request,
            exc.status,
            "intelligence_error",
            str(exc),
            retryable=exc.status in {429, 503},
        )

    application.state.settings = settings
    application.state.engine = build_engine(settings)
    application.state.session_factory = session_factory(application.state.engine)
    application.state.file_store = LocalFileStore(settings.upload_dir)

    application.add_exception_handler(HTTPException, http_error)
    application.add_exception_handler(RequestValidationError, validation_error)

    application.middleware("http")(request_context)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "If-Match",
        ],
        expose_headers=[
            "X-Request-ID",
            "Location",
            "ETag",
            "Retry-After",
        ],
    )

    application.include_router(router, prefix=settings.api_prefix)

    return application


app = create_app()
