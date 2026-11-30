from uuid import UUID
from fastapi import APIRouter, Depends, Request
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from app.api.dependencies import get_db
from app.models import Conversation, Document, Message, Project
from app.services import intelligence, memory
from app.ai.gemini import IntelligenceError
from app.services.records import DEFAULT_WORKSPACE_ID

router = APIRouter(tags=["Knowledge"])

class Query(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    query: str = Field(min_length=2, max_length=500)
    project_id: UUID | None = None
    kinds: list[Literal["memory", "document", "conversation", "project"]] = Field(
        default_factory=lambda:["memory","document","conversation","project"], min_length=1, max_length=4)

@router.post("/knowledge/search")
def search(body: Query, request: Request, session: Session = Depends(get_db)):
    if body.project_id and not memory.project(session, body.project_id):
        from fastapi import HTTPException
        raise HTTPException(404, "Project not found.")
    result = []
    if "memory" in body.kinds:
        for score,row in memory.ranked(session, request.app.state.settings, body.query,
                                       body.project_id, limit=12):
            result.append({"kind":"memory","id":row.id,"title":row.category,
                           "preview":row.content,"score":score,"project_id":row.project_id})
    term = body.query
    if "document" in body.kinds:
        try:
            hits = intelligence.retrieve(session, request.app.state.settings, DEFAULT_WORKSPACE_ID,
                body.query, None, "search result", project_id=body.project_id)
        except IntelligenceError:
            hits = []
        for item in hits:
            result.append({"kind":"document","id":item["document_id"],"title":item["filename"],
                           "preview":item["excerpt"],"score":item["score"],"page":item["page"]})
        # Keyword fallback also finds documents that have not been embedded yet.
        stmt = select(Document).where(Document.workspace_id == DEFAULT_WORKSPACE_ID,
            or_(Document.original_filename.icontains(term, autoescape=True), Document.extracted_text.icontains(term, autoescape=True)))
        if body.project_id: stmt = stmt.where(Document.project_id == body.project_id)
        for doc in session.scalars(stmt.limit(15)):
            if any(r["kind"] == "document" and r["id"] == doc.id for r in result): continue
            content = doc.extracted_text or ""
            at = content.casefold().find(body.query.casefold())
            excerpt = content[max(0, at-80):at+270] if at >= 0 else content[:270]
            result.append({"kind":"document","id":doc.id,"title":doc.original_filename,
                           "preview":excerpt,"score":.3,"page":None})
    if "conversation" in body.kinds:
        stmt = select(Message, Conversation).join(Conversation, Message.conversation_id == Conversation.id).where(
            Conversation.workspace_id == DEFAULT_WORKSPACE_ID,
            or_(Message.content.icontains(term, autoescape=True), Conversation.title.icontains(term, autoescape=True)))
        if body.project_id: stmt = stmt.where(Conversation.project_id == body.project_id)
        for message,chat in session.execute(stmt.limit(20)):
            result.append({"kind":"conversation","id":chat.id,"title":chat.title,
                           "preview":message.content[:350],"score":.4,"project_id":chat.project_id})
        titles = select(Conversation).where(Conversation.workspace_id == DEFAULT_WORKSPACE_ID,
                                            Conversation.title.icontains(term, autoescape=True))
        if body.project_id: titles = titles.where(Conversation.project_id == body.project_id)
        for chat in session.scalars(titles.limit(10)):
            if not any(item["kind"] == "conversation" and item["id"] == chat.id for item in result):
                result.append({"kind":"conversation","id":chat.id,"title":chat.title,
                               "preview":"Conversation title","score":.35,"project_id":chat.project_id})
    if "project" in body.kinds:
        projects = select(Project).where(Project.workspace_id == DEFAULT_WORKSPACE_ID,
                 or_(Project.name.icontains(term, autoescape=True), Project.description.icontains(term, autoescape=True)))
        if body.project_id: projects = projects.where(Project.id == body.project_id)
        for p in session.scalars(projects.limit(10)):
            result.append({"kind":"project","id":p.id,"title":p.name,"preview":p.description,
                           "score":.5,"project_id":p.id})
    return sorted(result,key=lambda item:-item["score"])[:50]
