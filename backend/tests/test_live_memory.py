"""Opt-in live provider check with an isolated SQLite database and synthetic content."""
import os
from uuid import uuid4

import pytest

from app.core.config import Settings
from test_upload import client, send


@pytest.mark.skipif(os.getenv("RECALLAI_LIVE_GEMINI") != "1", reason="opt-in billable Gemini check")
def test_live_memory_journey(client, tmp_path):
    api, _ = client
    configured = Settings()
    assert configured.gemini_api_key, "Configure the backend Gemini key."
    cfg = api.app.state.settings
    cfg.gemini_api_key = configured.gemini_api_key
    cfg.generation_model = configured.generation_model
    cfg.embedding_model = configured.embedding_model
    cfg.embedding_dim = configured.embedding_dim
    cfg.index_dir = tmp_path / "indexes"

    project = api.post("/api/v1/projects", json={"name": "Orion test project"})
    assert project.status_code == 201, project.text
    project_id = project.json()["id"]
    fact = "Orion uses FastAPI for its backend and Neon PostgreSQL for its database."
    memory = api.post("/api/v1/memories", json={
        "content": fact, "category": "project", "project_id": project_id,
        "subject": "Orion", "predicate": "uses database", "object": "Neon PostgreSQL",
    })
    assert memory.status_code == 201, memory.text
    ranked = api.post("/api/v1/memories/search", json={
        "query": "Orion backend database", "project_id": project_id,
    })
    assert ranked.status_code == 200, ranked.text
    assert any(item["id"] == memory.json()["id"] for item in ranked.json())

    chat = api.post("/api/v1/conversations", json={"project_id": project_id})
    assert chat.status_code == 201, chat.text
    answer = api.post(f"/api/v1/conversations/{chat.json()['id']}/turns", json={
        "mode": "question", "query": "Which backend and database does Orion use?",
        "project_id": project_id, "request_id": str(uuid4()),
    })
    assert answer.status_code == 200, answer.text
    assert "FastAPI" in answer.json()["content"]
    assert "PostgreSQL" in answer.json()["content"]
    assert any(item["id"] == memory.json()["id"] for item in
               answer.json()["response_metadata"]["memories"])
    follow_up = api.post(f"/api/v1/conversations/{chat.json()['id']}/turns", json={
        "mode": "question", "query": "Which one of those is the database?",
        "project_id": project_id, "after": answer.json()["id"], "request_id": str(uuid4()),
    })
    assert follow_up.status_code == 200, follow_up.text
    assert "PostgreSQL" in follow_up.json()["content"]



@pytest.mark.skipif(os.getenv("RECALLAI_LIVE_GEMINI") != "1", reason="opt-in billable Gemini check")
def test_live_memory_extraction(client, tmp_path):
    api, _ = client
    configured = Settings()
    assert configured.gemini_api_key, "Configure the backend Gemini key."
    cfg = api.app.state.settings
    cfg.gemini_api_key = configured.gemini_api_key
    cfg.generation_model = configured.generation_model
    cfg.embedding_model = configured.embedding_model
    cfg.embedding_dim = configured.embedding_dim
    cfg.index_dir = tmp_path / "indexes"
    project = api.post("/api/v1/projects", json={"name": "Orion test project"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    document = send(api, "orion-note.txt", b"Orion has a reusable Q-learning study checklist.", "text/plain")
    assert document.status_code == 201, document.text
    extracted = api.post("/api/v1/memories/extract", json={"document_id": document.json()["id"],
                                                       "project_id": project_id})
    assert extracted.status_code == 200, extracted.text
    assert all(item["source_id"] == document.json()["id"] for item in extracted.json())
