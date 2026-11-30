from app.services.intelligence import schedule
from fastapi import BackgroundTasks, APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.schemas.records import DocumentRead
from app.services import documents
from app.services.records import ensure_workspace

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentRead, status_code=201)
async def upload_document(
    request: Request,
    tasks: BackgroundTasks,
    file: UploadFile = File(...),
    session: Session = Depends(get_db),
):
    maximum = request.app.state.settings.max_upload_bytes
    try:
        data = await file.read(maximum + 1)
    finally:
        await file.close()
    name, extension = documents.validate_upload(file.filename, file.content_type, data, maximum)
    store = request.app.state.file_store
    record = documents.save_and_process(
        session, ensure_workspace(session).id, store, name,
        extension, file.content_type or "application/octet-stream", data,
    )
    cfg = request.app.state.settings
    if cfg.gemini_api_key and record.status == "completed":
        schedule(tasks, request.app.state.session_factory, cfg, record)
        from app.services.memory_extraction import run
        from app.services.memory import settings as memory_settings
        if memory_settings(session).auto_documents:
            tasks.add_task(run, request.app.state.session_factory, cfg, "document", record.id)
    return record
