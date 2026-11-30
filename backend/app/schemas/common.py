from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    application: str
    version: str


class ErrorField(BaseModel):
    path: str
    code: str
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    retryable: bool
    fields: list[ErrorField] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
