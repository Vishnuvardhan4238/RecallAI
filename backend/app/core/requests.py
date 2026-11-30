import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint

from app.core.exceptions import error_response
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger("recallai.requests")


async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
    request_id = uuid4().hex
    request.state.request_id = request_id
    started = perf_counter()

    try:
        response = await call_next(request)
    except SQLAlchemyError:
        logger.error("database request_id=%s", request_id)
        response = error_response(
            request, 503, "database_unavailable", "The database is temporarily unavailable.", retryable=True
        )
    except Exception as exc:
        # Exception messages and traceback locals can contain sensitive input.
        logger.error("unhandled request_id=%s exception=%s", request_id, type(exc).__name__)
        response = error_response(
            request, 500, "internal_error", "The server could not complete the request."
        )

    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_id=%s method=%s status=%s elapsed_ms=%.1f",
        request_id, request.method, response.status_code, (perf_counter() - started) * 1000,
    )
    return response
