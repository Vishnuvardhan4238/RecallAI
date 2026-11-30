import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app

LIVE = "/api/v1/health/live"
ORIGIN = "http://127.0.0.1:5173"


@pytest.fixture
def application():
    return create_app(Settings(_env_file=None, app_env="test", cors_allowed_origins=[ORIGIN]))


def test_startup_and_swagger(application):
    with TestClient(application) as client:
        assert client.app.state.settings.app_env == "test"
        assert client.get("/docs").status_code == 200
        schema = client.get("/openapi.json").json()
        assert schema["info"]["title"] == "RecallAI API"
        assert LIVE in schema["paths"]


def test_liveness_and_allowed_origin(application):
    with TestClient(application) as client:
        response = client.get(LIVE, headers={"Origin": ORIGIN})
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "application": "RecallAI", "version": "0.1.0"}
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["access-control-allow-origin"] == ORIGIN
        assert "X-Request-ID" in response.headers["access-control-expose-headers"]


def test_cors_preflight_and_unlisted_origin(application):
    headers = {"Origin": ORIGIN, "Access-Control-Request-Method": "GET"}
    with TestClient(application) as client:
        assert client.options(LIVE, headers=headers).status_code == 200
        headers["Origin"] = "https://unlisted.example"
        response = client.options(LIVE, headers=headers)
        assert response.status_code == 400
        assert "access-control-allow-origin" not in response.headers


def test_error_envelopes(application):
    @application.get("/test/{number}")
    def test_route(number: int):
        raise RuntimeError("private example value")

    with TestClient(application) as client:
        for route, status, code in [
            ("/unknown", 404, "not_found"),
            ("/test/wrong", 422, "validation_error"),
            ("/test/1", 500, "internal_error"),
        ]:
            response = client.get(route, headers={"Origin": ORIGIN})
            assert response.status_code == status
            assert response.json()["error"]["code"] == code
            assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
            assert response.headers["access-control-allow-origin"] == ORIGIN
            assert "private example value" not in response.text
            assert "wrong" not in response.text


def test_production_requires_explicit_https_origins():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", cors_allowed_origins=[ORIGIN])

    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", cors_allowed_origins=["*"])

    settings = Settings(
        _env_file=None, app_env="production", cors_allowed_origins=["https://app.example"]
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get(LIVE).status_code == 200
