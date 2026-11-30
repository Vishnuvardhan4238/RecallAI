from fastapi import APIRouter, Request, Response

from app.core.config import Settings
from app.schemas.common import HealthResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", response_model=HealthResponse, summary="Check API liveness")
def liveness(request: Request, response: Response) -> HealthResponse:
    settings: Settings = request.app.state.settings
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(application=settings.app_name, version=settings.app_version)


@router.get("/ready", response_model=HealthResponse, summary="Check database readiness")
def readiness(request: Request, response: Response) -> HealthResponse:
    engine = request.app.state.engine
    if engine is None:
        raise HTTPException(status_code=503)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503) from None
    response.headers["Cache-Control"] = "no-store"
    settings: Settings = request.app.state.settings
    return HealthResponse(application=settings.app_name, version=settings.app_version)
