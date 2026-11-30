"""Extend a bounded graph with relationships recorded in structured facts and study records."""
from sqlalchemy import select
from app.models.proactive import InsightBatch, LearningPath
from app.services.records import DEFAULT_WORKSPACE_ID


def extend_graph(session, project_id, memories, nodes, edges, complete=False):
    visible = {str(n["id"]) for n in nodes}

    def node(key, label, kind, detail):
        if key not in visible:
            visible.add(key)
            nodes.append(dict(id=key, label=label, kind=kind, detail=detail))

    def edge(left, right, relation, evidence):
        if str(left) in visible and str(right) in visible:
            edges.append(dict(from_id=left,to_id=right,relation=relation,evidence=evidence,inferred=False))

    for m in memories:
        if m.subject and m.predicate and m.object:
            for value in dict.fromkeys([m.subject,m.object]):
                key = f"concept:{m.project_id or 'workspace'}:{value.casefold()}"
                node(key, value, "concept", dict(content=value,project_id=m.project_id))
                edge(m.id, key, "mentions", m.content)
    batch = session.get(InsightBatch,(DEFAULT_WORKSPACE_ID,str(project_id or "workspace")))
    if batch and batch.fingerprint:
        for card in (batch.cards if complete else batch.cards[:6]):
            refs = [r for r in card["sources"] if r["id"] in visible]
            if not refs:
                continue
            key = "insight:"+card["id"]
            node(key, card["title"], "insight", dict(content=card["description"],category=card["category"],
                 confidence=card["confidence"],created_at=card["created_at"],project_id=project_id))
            for ref in refs:
                edge(key, ref["id"], "derived_from", ref["excerpt"])
    plans = select(LearningPath).where(LearningPath.workspace_id==DEFAULT_WORKSPACE_ID)
    if project_id:
        plans = plans.where(LearningPath.project_id==project_id)
    plans = plans.order_by(LearningPath.updated_at.desc(), LearningPath.id)
    for plan in session.scalars(plans if complete else plans.limit(4)):
        key=str(plan.id)
        node(key,plan.goal,"learning path",dict(content=plan.goal,project_id=plan.project_id,created_at=plan.created_at))
        edge(plan.project_id,key,"contains",plan.goal)
        for i,step in enumerate(plan.steps if complete else plan.steps[:12]):
            topic=f"{key}:step:{i}"
            node(topic,step["title"],"learning topic",dict(content=step.get("objective") or step["checkpoint"],
                 project_id=plan.project_id,created_at=plan.created_at))
            edge(topic,key,"part_of",plan.goal)
            if step.get("source"):
                edge(topic,step["source"]["id"],"supported_by",step["source"]["excerpt"])

