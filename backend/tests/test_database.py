from uuid import UUID, uuid4
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from alembic import command
from alembic.config import Config
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.models import Conversation, Document, Message, Workspace
from app.services import records


@pytest.fixture
def client():
    engine = create_engine("sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    app = create_app(Settings(_env_file=None, app_env="test", database_url=None))
    app.state.engine = engine
    app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def test_models_registered_and_document_crud(client):
    assert set(inspect(client.app.state.engine).get_table_names()) == {"workspaces", "documents", "conversations", "messages", "document_chunks", "projects", "memories", "memory_sources", "memory_links", "memory_settings", "memory_revisions", "intelligence_controls", "insight_batches", "learning_paths", "knowledge_reviews", "review_events"}
    with client.app.state.session_factory() as session:
        workspace = records.ensure_workspace(session)
        record = records.create_document(
            session, workspace.id, original_filename="example.pdf", filename="stored.pdf",
            file_extension="pdf", mime_type="application/pdf", file_size=10,
            storage_reference="private/example.pdf",
        )
        session.commit()
        identifier = record.id
        assert records.document(session, workspace.id, identifier).status == "uploaded"
        records.update_document(session, record, status="processing")
        session.commit()
        assert records.documents(session, workspace.id)[0].status == "processing"
    assert client.get("/api/v1/documents").json()[0]["id"] == str(identifier)
    assert client.get(f"/api/v1/documents/{identifier}").status_code == 200
    assert client.delete(f"/api/v1/documents/{identifier}").status_code == 204
    assert client.get(f"/api/v1/documents/{identifier}").status_code == 404


def test_conversations_messages_and_cascade(client):
    root = "/api/v1/conversations"
    assert client.get(root).json() == []
    created = client.post(root, json={"title": "Research"}).json()
    identifier = created["id"]
    assert client.get(f"{root}/{identifier}").json()["title"] == "Research"
    assert client.patch(f"{root}/{identifier}", json={"title": "Revised"}).json()["title"] == "Revised"
    messages = f"{root}/{identifier}/messages"
    first = client.post(messages, json={"role": "user", "content": "First"}).json()
    second = client.post(messages, json={"role": "assistant", "content": "Second"}).json()
    assert [item["content"] for item in client.get(messages).json()] == ["First", "Second"]
    assert client.get(root).json()[0]["title"] == "Revised"
    assert client.delete(f"{root}/{identifier}").status_code == 204
    assert client.get(messages).status_code == 404
    with client.app.state.session_factory() as session:
        assert session.get(Message, UUID(first["id"])) is None
        assert session.get(Message, UUID(second["id"])) is None


def test_invalid_and_missing_records(client):
    assert client.get("/api/v1/documents/not-a-uuid").status_code == 422
    assert client.get(f"/api/v1/documents/{uuid4()}").status_code == 404
    assert client.post("/api/v1/conversations", json={"title": ""}).status_code == 422
    assert client.post(f"/api/v1/conversations/{uuid4()}/messages", json={"role": "user", "content": "Hi"}).status_code == 404
    conversation_id = client.post("/api/v1/conversations", json={"title": "Valid"}).json()["id"]
    assert client.post(f"/api/v1/conversations/{conversation_id}/messages", json={"role": "bot", "content": "Hi"}).status_code == 422


def test_health_and_config():
    app = create_app(Settings(_env_file=None, app_env="test", database_url=None))
    with TestClient(app) as client:
        assert client.get("/api/v1/health/live").status_code == 200
        assert client.get("/api/v1/health/ready").status_code == 503

    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="sqlite:///private.db")


def test_migration_matches_registered_models(tmp_path):
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'schema.db'}")
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "migrations"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        difference = compare_metadata(MigrationContext.configure(connection), Base.metadata)
        assert difference == []
    engine.dispose()
