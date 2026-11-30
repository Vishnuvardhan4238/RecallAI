"""Optional account verification. Uses synthetic documents in temporary SQLite."""
import os
from uuid import uuid4

import pytest

from app.core.config import Settings
from test_upload import client, send


@pytest.mark.skipif(os.getenv("RECALLAI_LIVE_GEMINI") != "1", reason="opt-in billable Gemini check")
def test_live_document_journey(client, tmp_path):
    api, _ = client
    live = Settings()
    cfg = api.app.state.settings
    assert live.gemini_api_key, "Configure the backend Gemini key for this check."
    cfg.gemini_api_key = live.gemini_api_key
    cfg.generation_model = live.generation_model
    cfg.embedding_model = live.embedding_model
    cfg.embedding_dim = live.embedding_dim
    cfg.index_dir = tmp_path / "indexes"
    ids = []
    for name, text in [
        ("Alpha", "Alpha uses copper for its first coil and silver for its second coil."),
        ("Beta", "Beta uses iron for both coils."),
    ]:
        doc = send(api, name + ".txt", text.encode(), "text/plain").json()["id"]
        assert api.get(f"/api/v1/documents/{doc}/intelligence").json()["status"] == "ready"
        ids.append(doc)
    chat = api.post("/api/v1/conversations", json={}).json()["id"]
    head = None
    for mode, question, scope in [
        ("question", "Which two metals does Alpha use?", ids[:1]),
        ("question", "Which one does it use for the second?", ids[:1]),
        ("summary", "Summarize the coil materials.", ids[:1]),
        ("compare", "Compare both documents' coil materials.", ids),
    ]:
        result = api.post(f"/api/v1/conversations/{chat}/turns", json={
            "mode": mode, "query": question, "document_ids": scope,
            "after": head, "request_id": str(uuid4()),
        })
        assert result.status_code == 200, result.text
        answer = result.json()
        assert "silver" in answer["content"].lower(), answer["content"]
        assert {s["document_id"] for s in answer["response_metadata"]["sources"]} == set(scope)
        head = answer["id"]
