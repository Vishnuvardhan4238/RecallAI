from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import generation
from app.ai.chunking import units
from app.ai.gemini import IntelligenceError
from app.api.dependencies import get_db
from app.models import Chunk
from app.services import intelligence as ai, records

router = APIRouter(tags=["Intelligence"])


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    document_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=50)


class Source(BaseModel):
    document_id: UUID
    filename: str
    chunk_id: UUID
    chunk_index: int
    page: int | None
    excerpt: str
    score: float | None


class Answer(BaseModel):
    answer: str
    sources: list[Source]


def document(session, identifier):
    doc = records.document(session, records.DEFAULT_WORKSPACE_ID, identifier)
    if not doc:
        raise HTTPException(404)
    return doc


@router.post("/documents/{identifier}/process", status_code=202)
def process(identifier: UUID, request: Request, tasks: BackgroundTasks, session: Session = Depends(get_db)):
    doc = document(session, identifier)
    cfg = request.app.state.settings
    if doc.status != "completed":
        raise HTTPException(409, "Extraction must finish successfully first.")
    if not cfg.gemini_api_key:
        raise IntelligenceError("Set GEMINI_API_KEY in the backend environment and restart RecallAI.")
    ai.schedule(tasks, request.app.state.session_factory, cfg, doc)
    return {"document_id": doc.id, "accepted": True}


@router.get("/documents/{identifier}/intelligence")
def status(identifier: UUID, request: Request, session: Session = Depends(get_db)):
    doc = document(session, identifier)
    total, embedded = session.execute(select(func.count(Chunk.id), func.count(Chunk.vector)).where(Chunk.document_id == identifier)).one()
    state = ai.current_status(doc, request.app.state.settings)
    return {"status": state, "error": doc.ai_error, "total": total, "embedded": embedded}


@router.get("/documents/{identifier}/chunks", response_model=list[Source])
def chunks(identifier: UUID, offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100),
           session: Session = Depends(get_db)):
    doc = document(session, identifier)
    pages = units(doc)
    return [ai.source(doc, c, pages) for c in session.scalars(ai.selected_chunks(identifier).offset(offset).limit(limit))]


@router.post("/search", response_model=list[Source])
def search(body: Question, request: Request, session: Session = Depends(get_db)):
    return ai.retrieve(session, request.app.state.settings, records.DEFAULT_WORKSPACE_ID,
                       body.query, body.document_ids, "search result")


@router.post("/ask", response_model=Answer)
def ask(body: Question, request: Request, session: Session = Depends(get_db)):
    cfg = request.app.state.settings
    sources = ai.retrieve(session, cfg, records.DEFAULT_WORKSPACE_ID, body.query, body.document_ids, "question answering")
    session.commit()
    return generation.answer(cfg, body.query, sources)
