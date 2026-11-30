"""Read-only lexical inspection. No model, embedding provider or network calls."""
import json
from uuid import UUID
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from app.ai.chunking import units
from app.ai.conversation import evidence_context
from app.ai.gemini import IntelligenceError
from app.models import Chunk, Document, MemorySource
from app.services import dialogue, intelligence as ai, memory, records
from app.services.topics import terms


class Preview(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    mode: Literal["question","general"] = "question"
    project_id: UUID | None = None
    document_ids: list[UUID] | None = Field(None, max_length=50)
    conversation_id: UUID | None = None


def inspect(session, cfg, body):
    workspace = records.DEFAULT_WORKSPACE_ID
    if body.project_id and not memory.project(session, body.project_id):
        raise IntelligenceError("Project unavailable.", 404)
    history = []
    if body.conversation_id:
        chat = dialogue.owned(session, body.conversation_id)
        if chat.project_id != body.project_id:
            raise IntelligenceError("Conversation belongs to another project.", 409)
        history = dialogue.history_for(dialogue.recent(session, chat.id), body)
    recalled = dialogue.recall(session, cfg, workspace, body, semantic=False)
    memories = [dict(id=str(m.id), content=m.content, score=round(score, 4), source=m.source_type,
                     source_id=m.source_id, project_id=m.project_id) for score,m in recalled]
    if body.document_ids and memories:
        origins = session.scalars(select(MemorySource).where(
            MemorySource.memory_id.in_([row.id for _,row in recalled]),
            MemorySource.source_type=="document", MemorySource.source_id.in_(body.document_ids)
        ).order_by(MemorySource.id))
        scoped_ids = {str(ref.memory_id):ref.source_id for ref in origins}
        for entry in memories:
            if entry["source"]=="document" and entry["source_id"] not in body.document_ids:
                entry["source_id"] = scoped_ids.get(entry["id"])
    words = terms(body.query)
    hits = []
    examined = 0
    if body.mode == "question":
        docs = select(Document.id).where(Document.workspace_id==workspace)
        if body.project_id:
            docs = docs.where(Document.project_id==body.project_id)
        if body.document_ids:
            docs = docs.where(Document.id.in_(body.document_ids))
            if set(session.scalars(docs)) != set(body.document_ids):
                raise IntelligenceError("Selected document unavailable.", 404)
        # Bound local work and never load chunk vectors. Load each document's pages once.
        rows = select(Chunk).where(Chunk.document_id.in_(docs.where(Document.ai_status=="ready"))
            ).order_by(Chunk.document_id, Chunk.position).limit(1500)
        last = None
        for chunk in session.scalars(rows):
            if last != chunk.document_id:
                doc = session.get(Document, chunk.document_id)
                pages = units(doc)
                last = doc.id
            examined += 1
            hit = ai.source(doc, chunk, pages)
            shared = sorted(words & terms(hit["excerpt"]))
            if shared:
                hit.update(score=round(len(shared)/len(words), 4), matched=shared)
                hits.append(hit)
        hits.sort(key=lambda h: -h["score"])
        hits = hits[:cfg.retrieval_count]
    context = evidence_context(body.query, hits, [*history, *({"role":"memory","text":m["content"]} for m in memories)])
    if body.mode=="general" or (not hits and memories):
        context = dict(question=body.query, history=history, memories=[
            {k:m[k] for k in ("id","content","source")} for m in memories])
    return dict(query=body.query, filters=body.model_dump(exclude={"query"}, mode="json"),
                method="Local keyword overlap for passages; keyword overlap and saved importance for memories",
                examined=examined, chunk_cap=1500, memories=memories, chunks=hits, context=context,
                estimated_tokens=(len(json.dumps(context,ensure_ascii=False))+3)//4, gemini_called=False)

