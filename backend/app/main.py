import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.ai.gemini import IntelligenceError
from app.core.exceptions import error_response
from app.api.router import router
from app.core.config import Settings
from app.core.exceptions import http_error, validation_error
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
    development_docs = settings.app_env != "production"
    application = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="RecallAI document intelligence API.",
        docs_url="/docs" if development_docs else None,
        redoc_url="/redoc" if development_docs else None,
        openapi_url="/openapi.json" if development_docs else None,
        lifespan=lifespan,
    )
    @application.exception_handler(IntelligenceError)
    async def ai_error(request, exc):
        return error_response(request, exc.status, "intelligence_error", str(exc), retryable=exc.status in {429, 503})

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
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "If-Match"],
        expose_headers=["X-Request-ID", "Location", "ETag", "Retry-After"],
    )
    application.include_router(router, prefix=settings.api_prefix)
    return application


app = create_app()
