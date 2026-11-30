from uuid import uuid4
from test_upload import client, send

def test_memory_lifecycle_and_project_scope(client):
    api, _ = client
    base = "/api/v1"
    project = api.post(base + "/projects", json={"name": "RecallAI"}).json()
    assert project["name"] == "RecallAI"
    body = {"content": "RecallAI uses FastAPI.", "category": "project", "project_id": project["id"]}
    memory = api.post(base + "/memories", json=body)
    assert memory.status_code == 201
    identifier = memory.json()["id"]
    duplicate = api.post(base + "/memories", json=body).json()
    assert duplicate["id"] == identifier
    assert api.post(base + "/memories", json={"content": "", "category": "knowledge"}).status_code == 422
    assert api.post(base + "/memories", json={**body,"project_id":str(uuid4())}).status_code == 422
    assert api.post(base + "/memories/search", json={"query":"FastAPI","project_id":project["id"]}).json()[0]["id"] == identifier
    assert api.post(base + "/memories/search", json={"query":"FastAPI","project_id":str(uuid4())}).json() == []
    assert {node["kind"] for node in api.get(base + "/memories/graph").json()["nodes"]} == {"memory", "project"}
    assert api.patch(base + "/memories/" + identifier, json={"pinned":True}).json()["pinned"]
    assert api.delete(base + "/memories/" + identifier).status_code == 204
    assert api.get(base + "/memories/" + identifier).status_code == 404

def test_relationships_and_controls(client):
    api,_ = client
    base="/api/v1"
    ids=[api.post(base+"/memories",json={"content":t,"category":"knowledge"}).json()["id"]
         for t in ("Q-learning uses value functions.","Bellman equation relates to values.")]
    assert api.post(base+"/memories/relationships",json={"from_id":ids[0],"to_id":ids[1],
           "relation":"related_to","evidence":"The user explicitly linked the concepts."}).status_code == 201
    assert len(api.get(base+"/memories/graph").json()["edges"]) == 1
    assert api.post(base+"/memories/relationships",json={"from_id":ids[0],"to_id":str(uuid4()),
           "relation":"uses","evidence":"Something"}).status_code == 422
    controls={"auto_conversations":False,"auto_documents":False,"retrieval_enabled":False}
    assert api.put(base+"/memories/settings",json=controls).json() == controls

def test_conflict_history_graph_and_unified_search(client):
    api,_=client
    root="/api/v1"
    project=api.post(root+"/projects",json={"name":"Alpha"}).json()["id"]
    body={"category":"project","project_id":project,"subject":"Alpha","predicate":"uses database"}
    old=api.post(root+"/memories",json={**body,"content":"Alpha uses SQLite.","object":"SQLite"}).json()["id"]
    current=api.post(root+"/memories",json={**body,"content":"Alpha uses PostgreSQL.","object":"PostgreSQL"}).json()["id"]
    conflicts=api.get(root+"/memory-conflicts").json()
    assert {m["id"] for m in conflicts[0]}=={old,current}
    graph=api.get(root+"/memories/graph",params={"project_id":project}).json()
    assert any(e["from_id"]==project and e["to_id"]==current for e in graph["edges"])
    found=api.post(root+"/knowledge/search",json={"query":"PostgreSQL","project_id":project,
                                                  "kinds":["memory","project"]}).json()
    assert found[0]["kind"]=="memory"
    assert api.post(root+"/memory-conflicts/resolve",json={"keep_id":current,"reason":"changed"}).json()["resolved"]==1
    assert api.get(root+"/memories/"+old).json()["active"] is False
    assert api.get(root+"/memories/"+old+"/history").json()[0]["reason"]=="changed"


def test_project_document_assignment_and_keyword_search(client):
    api,_=client
    root="/api/v1"
    project=api.post(root+"/projects",json={"name":"Research"}).json()["id"]
    doc=send(api,"research.txt",b"Exploration balances trying new actions with known rewards.","text/plain").json()
    assigned=api.patch(root+"/documents/"+doc["id"]+"/project",json={"project_id":project})
    assert assigned.status_code==200
    assert assigned.json()["project_id"]==project
    found=api.post(root+"/knowledge/search",json={"query":"Exploration","project_id":project,
                                                  "kinds":["document"]})
    assert found.status_code==200
    assert found.json()[0]["id"]==doc["id"]
    assert "Exploration" in found.json()[0]["preview"]
    assert api.patch(root+"/documents/"+doc["id"]+"/project",json={"project_id":str(uuid4())}).status_code==404
    other=api.post(root+"/projects",json={"name":"Exploration archive"}).json()["id"]
    chat=api.post(root+"/conversations",json={"title":"Exploration discussion","project_id":project})
    assert chat.status_code==201
    matches=api.post(root+"/knowledge/search",json={"query":"Exploration","project_id":project,
                                                    "kinds":["conversation","project"]}).json()
    assert any(item["id"]==chat.json()["id"] for item in matches)
    assert all(item["id"]!=other for item in matches)
    assert api.post(root+"/knowledge/search",json={"query":"Exploration","kinds":["unknown"]}).status_code==422


def test_extraction_requires_exact_evidence_and_deduplicates(client, monkeypatch):
    from app.api.routes import memory as route
    api,_=client
    quote="Bellman equations relate values to expected future rewards."
    doc=send(api,"learning.txt",quote.encode(),"text/plain").json()
    monkeypatch.setattr(route,"completion",lambda *_args: '{"facts":['
        '{"content":"Bellman equations relate values to rewards.","category":"knowledge",'
        '"quote":"Bellman equations relate values to expected future rewards."},'
        '{"content":"Unsupported claim","category":"knowledge","quote":"fabricated quote"}]}')
    root="/api/v1"
    first=api.post(root+"/memories/extract",json={"document_id":doc["id"]})
    assert first.status_code==200
    assert len(first.json())==1
    assert first.json()[0]["source_id"]==doc["id"]
    second=api.post(root+"/memories/extract",json={"document_id":doc["id"]})
    assert len(second.json())==1
    assert second.json()[0]["id"]==first.json()[0]["id"]


def test_different_context_requires_evidence_and_retains_both_facts(client):
    api,_=client
    root="/api/v1"
    fact={"category":"knowledge","subject":"training","predicate":"uses"}
    first=api.post(root+"/memories",json={**fact,"content":"Training uses CPU in one lab.","object":"CPU"}).json()["id"]
    second=api.post(root+"/memories",json={**fact,"subject":"Training","predicate":"Uses",
                                              "content":"Training uses GPU in another lab.","object":"GPU"}).json()["id"]
    assert len(api.get(root+"/memory-conflicts").json())==1
    assert api.post(root+"/memory-conflicts/resolve",json={"keep_id":second,
        "reason":"different_context"}).status_code==422
    result=api.post(root+"/memory-conflicts/resolve",json={"keep_id":second,
        "reason":"different_context","context_note":"The two labs use different hardware."})
    assert result.status_code==200
    assert api.get(root+"/memory-conflicts").json()==[]
    assert api.get(root+"/memories/"+first).json()["active"] is True
    assert api.get(root+"/memories/"+second).json()["active"] is True
    assert any(edge["relation"]=="different_context" for edge in api.get(root+"/memories/graph").json()["edges"])


def test_opt_in_automatic_document_extraction(client, monkeypatch):
    import numpy as np
    from pydantic import SecretStr
    from app.api.routes import upload as upload_route
    from app.services import memory_extraction
    from app.ai import embeddings
    api,_=client
    api.app.state.settings.gemini_api_key=SecretStr("fixture-only")
    monkeypatch.setattr(upload_route,"schedule",lambda *_args:None)
    monkeypatch.setattr(embeddings,"embed",lambda cfg, texts: np.ones((len(texts),cfg.embedding_dim),dtype=np.float32))
    quote="Orion uses FastAPI for its document service."
    monkeypatch.setattr(memory_extraction,"completion",lambda *_args: '{"facts":['
        '{"content":"Orion uses FastAPI.","category":"knowledge",'
        '"quote":"Orion uses FastAPI for its document service."}]}')
    root="/api/v1"
    controls={"auto_conversations":False,"auto_documents":True,"retrieval_enabled":True}
    assert api.put(root+"/memories/settings",json=controls).status_code==200
    doc=send(api,"decision.txt",quote.encode(),"text/plain")
    assert doc.status_code==201
    saved=api.get(root+"/memories").json()
    assert len(saved)==1
    assert saved[0]["source_id"]==doc.json()["id"]
    assert saved[0]["evidence"]==quote
