import json
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import numpy as np
import pytest
from pydantic import SecretStr
from app.ai import embeddings, generation
from app.ai.chunking import spans
from app.ai.gemini import IntelligenceError
from app.core.config import Settings
from test_upload import client, send


@pytest.fixture
def models(monkeypatch):
    client_mock = MagicMock()
    monkeypatch.setattr("app.ai.gemini.genai.Client", client_mock)
    return client_mock.return_value.__enter__.return_value.models


def test_page_windows():
    text = "Sentence about apples. " * 12
    ranges = list(spans(text, 60, 10))
    assert ranges[0][0] == 0 and ranges[-1][1] == len(text)
    assert all(a < b <= a + 60 for a, b in ranges)
    assert all(b - c == 10 for (_, b), (c, _) in zip(ranges, ranges[1:]))
    assert text[:ranges[0][1]].endswith(". ")
    assert list(spans("   ", 60, 10)) == []


def test_sdk_embedding_validation(models):
    cfg = Settings(_env_file=None, gemini_api_key="test", embedding_dim=2)
    for values in ([0, 0], [1], [float("nan"), 2]):
        models.embed_content.return_value = SimpleNamespace(embeddings=[SimpleNamespace(values=values)])
        with pytest.raises(IntelligenceError):
            embeddings.embed(cfg, ["abc"])
    models.embed_content.return_value.embeddings[0].values = [3, 4]
    np.testing.assert_allclose(embeddings.embed(cfg, ["abc"]), [[0.6, 0.8]])
    failure = Exception("private provider details")
    failure.code = 429
    models.embed_content.side_effect = failure
    with pytest.raises(IntelligenceError) as caught:
        embeddings.embed(cfg, ["abc"])
    assert caught.value.status == 429 and "private" not in str(caught.value)
    failure.code = 503
    with pytest.raises(IntelligenceError) as unavailable:
        embeddings.embed(cfg, ["abc"])
    assert unavailable.value.status == 503
    assert "temporarily unavailable" in str(unavailable.value)


def test_scoped_search_grounded_answer_and_repair(client, models, tmp_path):
    api, _ = client
    cfg = api.app.state.settings
    cfg.index_dir = tmp_path / "indexes"
    cfg.embedding_dim = 2
    cfg.gemini_api_key = SecretStr("fixture")
    def vectors(contents, **kwargs):
        return SimpleNamespace(embeddings=[
            SimpleNamespace(values=[1, 0] if "apple" in c.parts[0].text else [0, 1]) for c in contents])
    models.embed_content.side_effect = vectors
    root = "/api/v1"
    a = send(api, "fruit.txt", b"An apple is red.", "text/plain").json()["id"]
    b = send(api, "ore.txt", b"Iron is grey.", "text/plain").json()["id"]
    route = f"{root}/documents/{a}"
    assert api.get(route + "/intelligence").json() == {"status":"ready","embedded":1,"total":1,"error":None}
    chunk = api.get(route + "/chunks").json()[0]
    assert chunk["excerpt"] == "An apple is red."
    assert api.post(route + "/process").status_code == 202
    assert models.embed_content.call_count == 2
    payload = {"query":"apple color?"}
    for corrupt in (False, True):
        path = cfg.index_dir / (a.replace("-", "") + ".faiss")
        if corrupt:
            path.write_bytes(b"damaged")
        else:
            path.unlink()
        hits = api.post(root + "/search", json=payload).json()
        assert [h["chunk_id"] for h in hits] == [chunk["chunk_id"]] and path.is_file()
    models.generate_content.return_value.text = json.dumps({"claims":[
        {"statement":"The apple is red.", "source":1, "quote":"apple is red"}]})
    result = api.post(root + "/ask", json=payload).json()
    assert result["answer"] == "The apple is red. [1]"
    assert result["sources"][0]["chunk_id"] == chunk["chunk_id"]
    context = json.loads(models.generate_content.call_args.kwargs["contents"])
    assert context["passages"] == [{"source":1, "text":"An apple is red."}]
    absent = api.post(root + "/ask", json={**payload,"document_ids":[b]}).json()
    assert absent == {"answer":generation.ABSENT,"sources":[]}
    assert models.generate_content.call_count == 1
    models.generate_content.return_value.text = '{"claims":[{"statement":"wrong","source":1,"quote":"fiction"}]}'
    assert api.post(root + "/ask", json=payload).json()["answer"] == generation.ABSENT
    assert api.post(root + "/search", json={**payload, "document_ids":[str(uuid4())]}).status_code == 404
    assert api.post(root + "/search", json={"query":" "}).status_code == 422
    assert api.delete(route).status_code == 204 and not path.exists()


def test_existing_document_retry(client, models, tmp_path):
    api, _ = client
    cfg = api.app.state.settings
    cfg.index_dir = tmp_path / "indexes"
    cfg.embedding_dim = 2
    identifier = send(api, "old.txt", b"Saved before AI.", "text/plain").json()["id"]
    route = "/api/v1/documents/" + identifier
    assert api.post(route + "/process").status_code == 503
    cfg.gemini_api_key = SecretStr("fixture")
    models.embed_content.side_effect = RuntimeError("secret")
    assert api.post(route + "/process").status_code == 202
    status = api.get(route + "/intelligence").json()
    assert status["status"] == "failed" and "secret" not in status["error"]
    models.embed_content.side_effect = None
    models.embed_content.return_value = SimpleNamespace(embeddings=[SimpleNamespace(values=[1,0])])
    api.post(route + "/process")
    assert api.get(route + "/intelligence").json()["status"] == "ready"
