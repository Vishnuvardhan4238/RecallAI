from test_upload import client, send

ROOT = "/api/v1"
AI = ROOT+"/intelligence"


def test_insights_control_cache_and_scope(client):
    api,_ = client
    p = api.post(ROOT+"/projects",json={"name":"Atlas","description":"Index archives"}).json()["id"]
    other = api.post(ROOT+"/projects",json={"name":"Other"}).json()["id"]
    for name in ("one","two"):
        doc = send(api,name+".txt",b"Archival checksum audit is pending.","text/plain").json()
        api.patch(ROOT+"/documents/"+doc["id"]+"/project",json={"project_id":p})
    settings = api.get(AI+"/dashboard").json()["controls"]
    api.put(AI+"/settings",json={**settings,"proactive":False})
    scope = {"project_id":p}
    assert api.get(AI+"/dashboard",params=scope).json()["status"]=="refresh_required"
    assert api.post(AI+"/refresh",params=scope).status_code==200
    results = api.get(AI+"/insights",params=scope).json()
    theme = next(c for c in results if c["category"]=="theme")
    assert len({s["id"] for s in theme["sources"]})==2
    assert all(s["project"]==p for c in results for s in c["sources"])
    assert api.post(AI+"/refresh",params=scope).status_code==200
    assert api.get(AI+"/insights",params=scope).json()==results
    assert api.delete(AI+"/insights/"+theme["id"],params=scope).status_code==204
    assert theme not in api.get(AI+"/insights",params=scope).json()
    assert api.get(AI+"/insights",params={"project_id":other}).json()==[]
    assert api.put(AI+"/settings",json={**settings,"recommendations":False}).status_code==200
    assert api.get(AI+"/dashboard",params=scope).json()["recommendations"]==[]


def test_conversation_gaps_privacy_and_updates(client):
    api,_=client
    for title in ["Revision","Practice"]:
        chat=api.post(ROOT+"/conversations",json={"title":title}).json()
        api.post(ROOT+"/conversations/"+chat["id"]+"/messages",
                 json={"role":"user","content":"How does backpropagation work?"})
    api.post(AI+"/refresh")
    gaps=api.get(AI+"/dashboard").json()["gaps"]
    assert gaps[0]["title"] == "Find a reference for backpropagation"
    assert len({s["id"] for s in gaps[0]["sources"]})==2
    assert all(s["kind"]=="conversation" for s in gaps[0]["sources"])
    m=api.post(ROOT+"/memories",json={"category":"knowledge","content":"Backpropagation reference","pinned":True}).json()
    assert api.get(AI+"/dashboard").json()["status"]=="processing"
    assert any(s["id"]==m["id"] for c in api.get(AI+"/insights").json() for s in c["sources"])
    api.put(ROOT+"/memories/settings",json={"auto_documents":False,"auto_conversations":False,"retrieval_enabled":False})
    api.post(AI+"/refresh")
    assert all(s["kind"]!="memory" for c in api.get(AI+"/insights").json() for s in c["sources"])


def test_paths_gaps_links_and_review(client):
    api,_=client
    def remember(content):
        return api.post(ROOT+"/memories",json={"content":content,"category":"knowledge","pinned":True}).json()["id"]
    a,b=remember("Gradient optimizer"),remember("Vector calculus")
    api.post(ROOT+"/memories/relationships",json={"from_id":a,"to_id":b,"relation":"depends_on","evidence":"The syllabus lists vector calculus first."})
    assert api.get(AI+"/dashboard").json()["status"]=="processing"
    board=api.get(AI+"/dashboard").json()
    assert board["gaps"][0]["confidence"]=="inferred"
    assert board["recommendations"][0]["importance"]>=board["recommendations"][-1]["importance"]
    assert board["gaps"][0]["sources"][0]["id"]==b
    path=api.post(AI+"/learning-paths",json={"goal":"Study optimizer"}).json()
    assert [s["source"]["id"] for s in path["steps"]]==[b,a]
    url=AI+"/learning-paths/"+path["id"]
    revised=api.patch(url,json={"step":0,"checkpoint":"Derive the gradient by hand."}).json()
    assert revised["steps"][0]["checkpoint"]=="Derive the gradient by hand."
    assert not revised["started"]
    assert api.patch(url,json={"checkpoint":"Missing step"}).status_code==422
    assert api.patch(url,json={"step":0,"done":True}).json()["steps"][0]["done"]
    assert api.delete(url).status_code==204
    assert api.get(AI+"/learning-paths").json()==[]
    assert api.post(AI+"/learning-paths",json={"goal":"Unseen subject"}).status_code==422
    assert api.post(AI+"/review",json={"memory_id":a,"outcome":"difficult"}).status_code==200
    assert a not in [r["id"] for r in api.get(AI+"/dashboard").json()["review"]]

