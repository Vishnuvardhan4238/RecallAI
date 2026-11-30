import re
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIRECTORY = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIRECTORY / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="RecallAI", min_length=1, max_length=80)
    app_version: str = Field(default="0.1.0", min_length=1, max_length=32)
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = False
    backend_host: str = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1, le=65535)
    api_prefix: str = "/api/v1"
    cors_allowed_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    database_url: str | None = None
    migration_database_url: str | None = None
    upload_dir: Path = BACKEND_DIRECTORY / "uploads"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=100 * 1024 * 1024)

    gemini_api_key: SecretStr | None = None
    generation_model: str = "gemini-3.5-flash"
    embedding_model: str = Field(default="gemini-embedding-2", max_length=150)
    embedding_dim: int = Field(default=768, ge=1, le=3072)
    chunk_size: int = Field(default=1600, ge=32, le=4000)
    chunk_overlap: int = Field(default=240, ge=0)
    retrieval_count: int = Field(default=5, ge=1, le=12)
    min_similarity: float = Field(default=0.4, ge=-1, le=1)
    index_dir: Path = BACKEND_DIRECTORY / "indexes"

    @model_validator(mode="after")
    def validate_chunk_window(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("Chunk overlap must be smaller than chunk size.")
        return self

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def validate_database_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme != "postgresql+psycopg" or not parsed.hostname or not parsed.path.strip("/"):
            raise ValueError("Use a PostgreSQL psycopg connection URL.")
        return value

    @field_validator("api_prefix")
    @classmethod
    def validate_prefix(cls, value: str) -> str:
        if not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)+", value):
            raise ValueError("Use an API path such as /api/v1 without a trailing slash.")
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.path or parsed.query or parsed.fragment
                or any(character in origin for character in "*?#")
                or any(character.isspace() for character in origin)
                or parsed.port == 0
            ):
                raise ValueError("Origins must be exact HTTP(S) origins without credentials or a path.")
        return origins

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.app_env == "production" and (
            not self.cors_allowed_origins
            or any(urlsplit(origin).scheme != "https" for origin in self.cors_allowed_origins)
        ):
            raise ValueError("Production requires an explicit HTTPS CORS allowlist.")
        return self
