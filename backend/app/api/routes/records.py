from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.schemas.records import ConversationCreate, ConversationRead, ConversationUpdate, DocumentRead, MessageCreate, MessageRead
from app.schemas.content import DocumentContent
from fastapi import Request
from pydantic import BaseModel, Field
from app.services import records
from app.services.intelligence import current_status, document_lock, index_path

router = APIRouter()

class ProjectAssignment(BaseModel):
    project_id: UUID | None


class DocumentSelection(BaseModel):
    document_ids: list[UUID] = Field(min_length=1, max_length=100)


@router.patch("/projects/{project_id}/documents", tags=["Documents"])
def assign_project_documents(project_id: UUID, body: DocumentSelection, session: Session = Depends(get_db)):
    from sqlalchemy import select
    from app.models import Document
    from app.services.memory import project
    if not project(session, project_id):
        raise HTTPException(404, "Project unavailable.")
    ids = set(body.document_ids)
    rows = list(session.scalars(select(Document).where(Document.workspace_id==records.DEFAULT_WORKSPACE_ID,
                               Document.id.in_(ids)).with_for_update()))
    if len(rows) != len(ids):
        raise HTTPException(404, "One or more documents are unavailable.")
    for row in rows:
        row.project_id = project_id
    session.commit()
    return {"assigned":len(rows)}


def workspace_id(session: Session) -> UUID:
    return records.ensure_workspace(session).id


@router.get("/documents", response_model=list[DocumentRead], tags=["Documents"])
def list_documents(request: Request, session: Session = Depends(get_db)):
    result = []
    for doc in records.documents(session, workspace_id(session)):
        item = DocumentRead.model_validate(doc)
        item.ai_status = current_status(doc, request.app.state.settings)
        result.append(item)
    return result


@router.get("/documents/{document_id}", response_model=DocumentRead, tags=["Documents"])
def get_document(document_id: UUID, session: Session = Depends(get_db)):
    record = records.document(session, workspace_id(session), document_id)
    if record is None:
        raise HTTPException(404)
    return record

@router.patch("/documents/{document_id}/project", response_model=DocumentRead, tags=["Documents"])
def assign_project(document_id: UUID, body: ProjectAssignment, session: Session = Depends(get_db)):
    record = records.document(session, workspace_id(session), document_id)
    if record is None: raise HTTPException(404)
    if body.project_id:
        from app.services.memory import project
        if not project(session, body.project_id): raise HTTPException(404, "Project not found.")
    record.project_id = body.project_id
    session.commit()
    return record


@router.get("/documents/{document_id}/content", response_model=DocumentContent, tags=["Documents"])
def get_document_content(document_id: UUID, session: Session = Depends(get_db)):
    record = records.document(session, workspace_id(session), document_id)
    if record is None:
        raise HTTPException(404)
    if record.status != "completed":
        raise HTTPException(409, "Document content is not available.")
    return DocumentContent(
        document_id=record.id, text=record.extracted_text or "",
        pages=(record.extraction_metadata or {}).get("pages", []),
    )


@router.delete("/documents/{document_id}", status_code=204, tags=["Documents"])
def delete_document(document_id: UUID, request: Request, session: Session = Depends(get_db)):
    record = records.document(session, workspace_id(session), document_id)
    if record is None:
        raise HTTPException(404)
    reference = record.storage_reference
    with document_lock(document_id):
        records.delete_document(session, record)
        session.commit()
        index_path(request.app.state.settings, document_id).unlink(missing_ok=True)
    try:
        request.app.state.file_store.delete(reference)
    except ValueError:
        pass  # Legacy metadata may refer to an external storage provider.
    return Response(status_code=204)


@router.post("/conversations", response_model=ConversationRead, status_code=201, tags=["Conversations"])
def create_conversation(body: ConversationCreate, session: Session = Depends(get_db)):
    if body.project_id:
        from app.services.memory import project
        if not project(session, body.project_id):
            raise HTTPException(404, "Project not found.")
    record = records.create_conversation(session, workspace_id(session), body.title, body.project_id)
    session.commit()
    return record


@router.get("/conversations", response_model=list[ConversationRead], tags=["Conversations"])
def list_conversations(session: Session = Depends(get_db)):
    return records.conversations(session, workspace_id(session))


@router.get("/conversations/{conversation_id}", response_model=ConversationRead, tags=["Conversations"])
def get_conversation(conversation_id: UUID, session: Session = Depends(get_db)):
    record = records.conversation(session, workspace_id(session), conversation_id)
    if record is None:
        raise HTTPException(404)
    return record


@router.patch("/conversations/{conversation_id}", response_model=ConversationRead, tags=["Conversations"])
def rename_conversation(conversation_id: UUID, body: ConversationUpdate, session: Session = Depends(get_db)):
    record = records.conversation(session, workspace_id(session), conversation_id)
    if record is None:
        raise HTTPException(404)
    records.rename_conversation(session, record, body.title)
    session.commit()
    return record


@router.delete("/conversations/{conversation_id}", status_code=204, tags=["Conversations"])
def delete_conversation(conversation_id: UUID, session: Session = Depends(get_db)):
    record = records.conversation(session, workspace_id(session), conversation_id)
    if record is None:
        raise HTTPException(404)
    records.delete_conversation(session, record)
    session.commit()
    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/messages", response_model=MessageRead, status_code=201, tags=["Messages"])
def create_message(conversation_id: UUID, body: MessageCreate, session: Session = Depends(get_db)):
    if records.conversation(session, workspace_id(session), conversation_id) is None:
        raise HTTPException(404)
    record = records.create_message(session, conversation_id, body.role, body.content)
    session.commit()
    return record


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageRead], tags=["Messages"])
def list_messages(conversation_id: UUID, session: Session = Depends(get_db)):
    if records.conversation(session, workspace_id(session), conversation_id) is None:
        raise HTTPException(404)
    return records.messages(session, conversation_id)
