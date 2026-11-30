import json
from types import SimpleNamespace
from uuid import uuid4
import pytest
from pydantic import SecretStr
from app.ai.generation import ABSENT
from app.services import analysis
from app.services.dialogue import history_for
from app.schemas.chat import Turn
from test_upload import client, send
from test_intelligence import models


@pytest.fixture
def library(client, models, tmp_path):
    api, _ = client
    cfg = api.app.state.settings
    cfg.gemini_api_key = SecretStr("mock")
    cfg.embedding_dim = 2
    cfg.index_dir = tmp_path / "index"
    models.embed_content.side_effect = lambda contents, **kw: SimpleNamespace(
        embeddings=[SimpleNamespace(values=[0,1]) for c in contents])
    a = send(api, "concepts.txt", b"Topics: learning and Markov decisions.", "text/plain").json()["id"]
    b = send(api, "methods.txt", b"Learning uses feedback.", "text/plain").json()["id"]
    calls = []
    def generate(contents, **kw):
        p = json.loads(contents)
        calls.append(p)
        if "passages" in p:
            refs = [{"passage": x["number"], "quote": x["text"][:60]} for x in p["passages"]]
            value = json.dumps({"findings":[{"text":"Learning and Markov decisions","kind":"document","references":refs}],
                                "suggestions":["How does feedback affect learning?"]})
        elif "history" in p:
            value = "Explain Markov decisions."
        return SimpleNamespace(text=value)
    models.generate_content.side_effect = generate
    chat = api.post("/api/v1/conversations", json={}).json()["id"]
    return api, f"/api/v1/conversations/{chat}", [a,b], calls


def payload(query="Explain the topics", **opts):
    return {"request_id":str(uuid4()), "query":query, **opts}


def test_followup_history_scope_and_idempotency(library, models):
    api, root, ids, calls = library
    first = payload(document_ids=ids)
    msg = api.post(root+"/turns", json=first).json()
    assert api.post(root+"/turns", json=first).json()["id"] == msg["id"]
    assert len(calls) == 1
    assert {s["document_id"] for s in msg["response_metadata"]["sources"]} == set(ids)
    follow = payload("Explain the second concept", after=msg["id"], document_ids=ids)
    answer = api.post(root+"/turns", json=follow).json()
    assert "Markov" in calls[-2]["history"][-1]["text"]
    assert "Explain Markov" in models.embed_content.call_args.kwargs["contents"][0].parts[0].text
    assert len(calls[-1]["history"]) == 2
    assert api.get(root).json()["title"] == first["query"]
    assert len(api.get(root+"/messages").json()) == 4
    scoped = payload("What next?", after=answer["id"],document_ids=ids[:1])
    assert api.post(root+"/turns", json=scoped).status_code == 200
    assert not calls[-1]["history"]
    other = api.post("/api/v1/conversations",json={}).json()["id"]
    assert api.get(f"/api/v1/conversations/{other}/messages").json() == []
    assert api.post(root+"/turns",json=payload(after=msg["id"])).status_code == 409


@pytest.mark.parametrize("style", list(analysis.STYLES))
def test_summary_styles(library, style):
    api, root, ids, calls = library
    answer = api.post(root+"/turns",json=payload(mode="summary", summary_type=style,document_ids=ids[:1])).json()
    assert analysis.STYLES[style] in calls[-1]["task"]
    assert answer["response_metadata"]["sources"][0]["document_id"] == ids[0]
    assert api.get("/api/v1/documents/"+ids[0]+"/original").content.startswith(b"Topics:")


def test_hierarchical_coverage_and_comparison(library):
    api, root, ids, calls = library
    cfg = api.app.state.settings
    cfg.chunk_size, cfg.chunk_overlap = 40, 5
    long_id = send(api, "long.txt", ("Early findings. " * 85 + "Final result: amber.").encode(),"text/plain").json()["id"]
    result = api.post(root+"/turns",json=payload(mode="summary",document_ids=[long_id])).json()
    assert result["response_metadata"]["sources"]
    assert any("amber" in s["text"] for c in calls for s in c.get("passages", []))
    assert len(calls)>2 and max(len(c["passages"]) for c in calls) <= 10
    cfg.chunk_size, cfg.chunk_overlap = 1600, 240
    compared_response = api.post(root+"/turns",json=payload(after=result["id"],mode="compare",document_ids=ids))
    assert compared_response.status_code == 200, compared_response.text
    compared = compared_response.json()
    assert {s["document_id"] for s in compared["response_metadata"]["sources"]} == set(ids)


def test_regenerate_failure_retry_and_clear(library, models):
    api, root, ids, _ = library
    first = payload(document_ids=ids)
    msg = api.post(root+"/turns",json=first).json()
    regen = {**first, "request_id":str(uuid4()), "regenerate":True, "after":msg["id"]}
    handler = models.generate_content.side_effect
    models.generate_content.side_effect = RuntimeError("private")
    assert api.post(root+"/turns",json=regen).status_code == 503
    assert api.get(root+"/messages").json()[-1]["id"] == msg["id"]
    models.generate_content.side_effect = handler
    assert api.post(root+"/turns",json=regen).status_code == 200
    assert len(api.get(root+"/messages").json()) == 2
    assert api.delete(root+"/messages").status_code == 204
    assert api.get(root+"/messages").json() == []
    assert api.post(root+"/turns",json=payload(document_ids=[str(uuid4())])).status_code == 404
    assert api.post(root+"/turns",json=payload(mode="summary")).status_code == 422
    assert api.post(root+"/turns",json=payload(mode="general")).json()["content"].startswith("**General knowledge**")


def test_older_matches_bounded():
    rows = [SimpleNamespace(id=i, role="user", content=("amber " if i==25 else "recent ")+"x"*1800,
                            response_metadata={"scope":{"documents":[],"general":False}}) for i in range(30)]
    selected = history_for(rows, Turn(request_id=uuid4(), query="amber"))
    assert len(selected)==7 and selected[0]["text"].startswith("amber")
    assert all(len(m["text"])<=1600 for m in selected)
