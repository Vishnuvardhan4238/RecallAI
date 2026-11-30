from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.api.dependencies import get_db
from app.api.routes.intelligence import document
from app.schemas.chat import Turn
from app.schemas.records import MessageRead
from app.services import dialogue

from app.services.retrieval_preview import Preview, inspect as inspect_retrieval

router = APIRouter()


@router.post("/chat/retrieval-preview", tags=["Conversations"])
def retrieval_preview(body: Preview, request: Request, session: Session = Depends(get_db)):
    return inspect_retrieval(session, request.app.state.settings, body)


@router.post("/conversations/{identifier}/turns", response_model=MessageRead, tags=["Conversations"])
def turn(identifier: UUID, body: Turn, request: Request, tasks: BackgroundTasks,
         session: Session = Depends(get_db)):
    answer = dialogue.save_turn(session, request.app.state.settings, identifier, body)
    from app.services.memory import settings as memory_settings
    if memory_settings(session).auto_conversations:
        from app.services.memory_extraction import run
        tasks.add_task(run, request.app.state.session_factory,
                       request.app.state.settings, "conversation", identifier)
    return answer


@router.delete("/conversations/{identifier}/messages", status_code=204, tags=["Conversations"])
def clear_history(identifier: UUID, session: Session = Depends(get_db)):
    dialogue.clear(session, identifier)
    return Response(status_code=204)


@router.get("/documents/{identifier}/original", response_class=FileResponse, tags=["Documents"])
def original(identifier: UUID, request: Request, session: Session = Depends(get_db)):
    doc = document(session, identifier)
    try:
        path = request.app.state.file_store.path(doc.storage_reference)
    except ValueError:
        raise HTTPException(404) from None
    if not path.is_file():
        raise HTTPException(404)
    pdf = doc.file_extension == "pdf"
    return FileResponse(path, media_type="application/pdf" if pdf else "application/octet-stream",
        filename=doc.original_filename, content_disposition_type="inline" if pdf else "attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
