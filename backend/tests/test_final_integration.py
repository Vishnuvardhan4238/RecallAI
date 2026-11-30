from uuid import UUID, uuid4

from app.models import Chunk, Memory
from app.services import memory_extraction
from app.services.records import DEFAULT_WORKSPACE_ID
from test_upload import client, send

API = "/api/v1"


def test_project_edits_preserve_membership_and_unassigned_sources_are_visible(client):
    api, _ = client
    project = api.post(API+"/projects", json={"name":"Atlas", "description":"Original goal"}).json()
    doc = send(api,"references.txt",b"A cited passage.","text/plain").json()["id"]
    free = send(api,"workspace.txt",b"General material.","text/plain").json()["id"]
    api.patch(API+"/documents/"+doc+"/project",json={"project_id":project["id"]})
    memory = api.post(API+"/memories", json={"category":"knowledge","content":"Atlas metrics",
                      "project_id":project["id"],"source_type":"document","source_id":doc,"evidence":"A cited passage."}).json()
    patch = API+"/projects/"+project["id"]
    assert api.patch(patch,json={"name":"  "}).status_code==422
    updated = api.patch(patch,json={"name":"Atlas II"}).json()
    assert updated["description"]=="Original goal" and updated["id"]==project["id"]
    assert api.patch(API+"/projects/"+str(uuid4()),json={"name":"Absent"}).status_code==404
    with api.app.state.session_factory() as db:
        chunk=Chunk(document_id=UUID(doc),position=0,start=0,end=15)
        db.add(chunk)
        db.commit()
        cid=str(chunk.id)
    scope={"complete":"true","project_id":project["id"]}
    graph=api.get(API+"/memories/graph",params=scope).json()
    nodes={n["id"]:n for n in graph["nodes"]}
    assert nodes[project["id"]]["label"]=="Atlas II" and free not in nodes
    assert all(e["from_id"] in nodes and e["to_id"] in nodes for e in graph["edges"])
    assert any(e["from_id"]==memory["id"] and e["to_id"]==doc for e in graph["edges"])
    assert nodes[cid]["detail"]["position"]==0 and "content" not in nodes[cid]["detail"]
    assert api.get(API+"/documents/"+doc+"/chunks",params={"offset":0,"limit":1}).json()[0]["excerpt"]=="A cited passage"
    all_nodes=api.get(API+"/memories/graph",params={"complete":"true"}).json()["nodes"]
    assert free in {n["id"] for n in all_nodes}
    assert api.get(API+"/documents/"+doc).json()["project_id"]==project["id"]


def test_document_selection_filters_document_memories_and_preserves_merged_provenance(client):
    api,_=client
    def upload(name, body):
        return send(api,name,body.encode(),"text/plain").json()["id"]
    a=upload("a.txt","Compass calibration is weekly. Compass bearings are magnetic.")
    b=upload("b.txt","Compass calibration is weekly.")
    def remember(doc,content):
        return api.post(API+"/memories",json={"category":"knowledge","content":content,
                        "source_type":"document","source_id":doc,"evidence":content}).json()["id"]
    shared=remember(a,"Compass calibration is weekly.")
    assert remember(b,"Compass calibration is weekly.")==shared
    remember(a,"Compass bearings are magnetic.")
    result=api.post(API+"/chat/retrieval-preview",json={"query":"Compass","document_ids":[b]}).json()
    assert [(m["id"],m["source_id"]) for m in result["memories"]]==[(shared,b)]
    assert result["gemini_called"] is False


def test_complete_topology_crosses_previous_memory_boundary(client):
    api,_=client
    project=api.post(API+"/projects",json={"name":"Long archive"}).json()["id"]
    with api.app.state.session_factory() as db:
        for i in range(104):
            db.add(Memory(workspace_id=DEFAULT_WORKSPACE_ID,project_id=UUID(project),category="knowledge",
                          source_type="user",content=f"Archive card {i}"))
        db.commit()
    graph=api.get(API+"/memories/graph",params={"project_id":project,"complete":True}).json()
    assert len([n for n in graph["nodes"] if n["kind"]=="memory"])==104
    assert len([e for e in graph["edges"] if e["from_id"]==project])==104


def test_conflict_resolution_preserves_distinct_context_and_duplicate_link_is_handled(client):
    api,_=client
    def remember(value):
        return api.post(API+"/memories",json={"content":"Atlas storage "+value,"subject":"Atlas",
                        "predicate":"stores in","object":value,"category":"project"}).json()["id"]
    current, separate=remember("PostgreSQL"),remember("Local cache")
    link={"from_id":separate,"to_id":current,"relation":"different_context","evidence":"The cache holds temporary files."}
    assert api.post(API+"/memories/relationships",json=link).status_code==201
    assert api.post(API+"/memories/relationships",json=link).status_code==409
    older=remember("SQLite")
    result=api.post(API+"/memory-conflicts/resolve",json={"keep_id":current,"reason":"changed"}).json()
    assert result["resolved"]==1
    assert api.get(API+"/memories/"+separate).json()["active"]
    assert not api.get(API+"/memories/"+older).json()["active"]


def test_extraction_worker_rechecks_consent_and_search_treats_wildcards_literally(client, monkeypatch):
    api,_=client
    doc=send(api,"guide.txt",b"Local guide text.","text/plain").json()["id"]
    calls=[]
    monkeypatch.setattr(memory_extraction,"extract_candidate",lambda *args:calls.append(args))
    memory_extraction.run(api.app.state.session_factory,api.app.state.settings,"document",UUID(doc))
    assert calls==[]
    api.post(API+"/conversations",json={"title":"Ordinary conversation"})
    result=api.post(API+"/knowledge/search",json={"query":"%%","kinds":["document","conversation","project"]})
    assert result.status_code==200 and result.json()==[]
    assert api.post(API+"/knowledge/search",json={"query":"  ","kinds":["document"]}).status_code==422

