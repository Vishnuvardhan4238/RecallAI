from datetime import date, timedelta
from uuid import UUID, uuid4

from app.models import Chunk, Document
from app.models.proactive import KnowledgeReview
from test_upload import client, send

ROOT = "/api/v1"
INTEL = ROOT + "/intelligence"


def project(api, name):
    return api.post(ROOT+"/projects", json={"name": name}).json()["id"]


def test_assignment_preserves_provenance_and_graph(client):
    api, _ = client
    p = project(api, "Atlas")
    text = "Vector search ranks passages by similarity."
    doc = send(api,"search.txt",text.encode(),"text/plain").json()["id"]
    memory = api.post(ROOT+"/memories",json={"content":text,"category":"knowledge",
        "source_type":"document","source_id":doc,"evidence":text}).json()
    url = ROOT+"/memories/"+memory["id"]
    edited = api.patch(url,json={"project_id":p,"category":"semantic"}).json()
    assert edited["content"]==text and edited["sources"]==memory["sources"]
    assert edited["confidence"]==memory["confidence"] and edited["category"]=="semantic"
    assert api.patch(url,json={"project_id":str(uuid4())}).status_code==404
    assert api.patch(url,json={"category":None}).status_code==422
    bulk = ROOT+"/projects/"+p+"/documents"
    assert api.patch(bulk,json={"document_ids":[doc,str(uuid4())]}).status_code==404
    assert api.get(ROOT+"/documents/"+doc).json()["project_id"] is None
    assert api.patch(bulk,json={"document_ids":[doc]}).json()["assigned"]==1
    graph=api.get(ROOT+"/memories/graph",params={"project_id":p}).json()
    assert any(e["from_id"]==memory["id"] and e["to_id"]==doc and e["relation"]=="derived_from"
               and e["evidence"]==text for e in graph["edges"])
    assert api.patch(url,json={"project_id":None}).json()["content"]==text
    assert api.get(ROOT+"/memories",params={"project_id":p}).json()==[]
    assert api.get(url+"/history").json()==[]
    assert [m["id"] for m in api.get(ROOT+"/memories",params={"query":"Vector","outside_project":p}).json()]==[memory["id"]]
    assert api.get(ROOT+"/memories",params={"query":"search","project_id":p}).json()==[]
    assert api.get(ROOT+"/memories",params={"query":"%"}).json()==[]


def test_legacy_schedule_preserves_known_dates(client):
    api,_=client
    mid=api.post(ROOT+"/memories",json={"content":"Existing review schedule","category":"knowledge"}).json()["id"]
    due=date(2028,4,20)
    with api.app.state.session_factory() as session:
        session.add(KnowledgeReview(memory_id=UUID(mid), due=due, last_review=date(2028,4,6), removed=False))
        session.commit()
    assert api.get(INTEL+"/review-history").json()==[]
    schedule=api.get(INTEL+"/review-schedule").json()
    assert schedule==[dict(memory_id=mid,content="Existing review schedule",due="2028-04-20",
                           last_review="2028-04-06",removed=False)]


def test_semantic_family_and_boilerplate():
    from app.services.proactive import generate
    records=[dict(kind="document",id=str(i),project="",date="2026-01-01",title=title,excerpt=body)
             for i,(title,body) in enumerate([
                 ("Neural design","Controlled technical test document. Neural networks use hidden layers."),
                 ("Attention","RecallAI upload. Transformers use attention.")])]
    cards=generate(records,[])
    theme=next(c for c in cards if c["category"]=="theme")
    assert "Deep learning architectures" in theme["title"]
    assert [s["highlight"] for s in theme["sources"]]==["Neural networks","Transformers"]
    assert all(s["excerpt"] in records[int(s["id"])]["excerpt"] for s in theme["sources"])
    for r in records:
        r["excerpt"]="Controlled technical test document. Retrieval and memory testing. Features and content."
    assert generate(records,[])==[]


def test_read_only_retrieval_no_provider_or_scope_leak(client, monkeypatch):
    api, _ = client
    p, other = project(api,"Atlas"), project(api,"Other")
    for space in (p, other):
        api.post(ROOT+"/memories",json={"content":"Orchid sampling protocol","category":"knowledge","project_id":space})
    doc = send(api,"plants.txt",b"Orchid roots need air.","text/plain").json()["id"]
    api.patch(ROOT+"/documents/"+doc+"/project", json={"project_id":p})
    with api.app.state.session_factory() as db:
        row=db.get(Document, UUID(doc))
        row.ai_status="ready"
        db.add(Chunk(document_id=row.id,position=0,start=0,end=len(row.extracted_text)))
        db.commit()
    def forbidden(*args, **kwargs):
        raise AssertionError("A retrieval preview invoked the provider")
    monkeypatch.setattr("app.ai.gemini.genai.Client",forbidden)
    api.app.state.settings.gemini_api_key="unused"
    q={"query":"Orchid roots","project_id":p,"document_ids":[doc]}
    url=ROOT+"/chat/retrieval-preview"
    result=api.post(url,json=q).json()
    assert not result["gemini_called"] and result["estimated_tokens"]>0
    assert [m["project_id"] for m in result["memories"]]==[p]
    assert result["chunks"][0]["matched"]==["orchid","roots"]
    assert result["context"]["passages"][0]["text"]=="Orchid roots need air."
    assert api.get(ROOT+"/conversations").json()==[]
    assert api.post(url,json={**q,"project_id":other}).status_code==404
    api.put(ROOT+"/memories/settings",json={"retrieval_enabled":False,"auto_documents":False,"auto_conversations":False})
    assert api.post(url,json=q).json()["memories"]==[]


def test_evidence_quality_comparison_and_empty_space(client):
    api,_=client
    project_id=project(api,"Empty project")
    for title,body in [("a","Model evaluation uses classification metrics. Precision measures label accuracy."),
                       ("b","Model evaluation uses validation metrics. Model drift requires monitoring.")]:
        send(api,title+".txt",("Controlled technical test document. RecallAI upload. "+body).encode(),"text/plain")
    api.post(INTEL+"/refresh")
    cards=api.get(INTEL+"/insights").json()
    theme=next(c for c in cards if c["category"]=="theme")
    assert "Model evaluation" in theme["title"]
    assert all(s["highlight"] in s["excerpt"] and "Controlled" not in s["excerpt"] for s in theme["sources"])
    result=api.get(INTEL+"/insights/"+theme["id"]+"/comparison").json()
    assert "Model evaluation" in result["common"] and len(result["sources"])==2
    assert result["relationships"]==[] and any(r["unique_passages"] for r in result["sources"])
    scope={"project_id":project_id}
    api.post(INTEL+"/refresh",params=scope)
    assert api.get(INTEL+"/dashboard",params=scope).json()["project_insights"]==[]
    assert api.get(INTEL+"/insights/"+theme["id"]+"/comparison",params=scope).status_code==404


def test_curriculum_checkpoint_and_review_intervals(client):
    api,_=client
    guide=api.post(INTEL+"/learning-paths",json={"goal":"Study reinforcement learning"}).json()
    steps=guide["steps"]
    assert len(steps)>=10 and steps[1]["prerequisite"]==steps[0]["title"]
    assert all(s["objective"] and s["criteria"] and s["practice"] and s["source"] is None for s in steps)
    path=INTEL+"/learning-paths/"+guide["id"]
    assert api.patch(path,json={"step":0,"resource_links":["javascript:bad"]}).status_code==422
    updated=api.patch(path,json={"step":0,"title":"Learning loop","objective":"Draw an agent",
        "criteria":"Label the reward","resource_links":["https://example.org/resource"],"done":True}).json()
    assert updated["steps"][0]["done"] and updated["steps"][0]["criteria"]=="Label the reward"
    mid=api.post(ROOT+"/memories",json={"content":"Monte Carlo methods use sampled returns.","category":"knowledge"}).json()["id"]
    coverage=api.get(INTEL+"/coverage",params={"domain":"Reinforcement learning"}).json()
    assert next(s for s in coverage if s["title"]=="Monte Carlo methods")["resources"][0]["id"]==mid
    controls=api.get(INTEL+"/dashboard").json()["controls"]
    api.put(INTEL+"/settings",json={**controls,"review_days":14,"learning":False})
    assert api.get(INTEL+"/coverage",params={"domain":"Reinforcement learning"}).json()==[]
    for outcome,days in [("understood",14),("difficult",1),("later",4),("remove",None)]:
        response=api.post(INTEL+"/review",json={"memory_id":mid,"outcome":outcome,"days":4}).json()
        entry=api.get(INTEL+"/review-history").json()[0]
        assert entry["outcome"]==outcome and entry["interval_days"]==days
        assert entry["next_due"]==response["due"]
        schedule=api.get(INTEL+"/review-schedule").json()[0]
        assert schedule["due"]==response["due"] and schedule["removed"]==(outcome=="remove")
        if days:
            assert date.fromisoformat(entry["next_due"])==date.fromisoformat(entry["recorded_at"][:10])+timedelta(days=days)
        else:
            assert response["due"] is None
    assert len(api.get(INTEL+"/review-history").json())==4 and api.get(ROOT+"/memories/"+mid).status_code==200

