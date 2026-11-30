from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.common import ErrorDetail, ErrorField, ErrorResponse


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    retryable: bool = False,
    fields: list[ErrorField] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(error=ErrorDetail(
        code=code,
        message=message,
        request_id=request.state.request_id,
        retryable=retryable,
        fields=fields,
    ))
    return JSONResponse(
        status_code=status, content=payload.model_dump(exclude_none=True), headers=headers
    )


async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    try:
        code = HTTPStatus(exc.status_code).name.lower()
        message = HTTPStatus(exc.status_code).phrase
    except ValueError:
        code, message = "request_failed", "The request could not be completed."
    if exc.status_code in {409, 413, 415, 422} and isinstance(exc.detail, str):
        message = exc.detail
    return error_response(
        request, exc.status_code, code, message,
        retryable=exc.status_code in {429, 502, 503, 504}, headers=exc.headers,
    )


async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [
        ErrorField(
            path=".".join(str(part) for part in issue["loc"]),
            code=issue["type"],
            message="The value is missing or invalid.",
        )
        for issue in exc.errors()
    ]
    return error_response(
        request, 422, "validation_error", "Check the request fields.", fields=fields
    )
