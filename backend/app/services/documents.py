from datetime import datetime, timezone
from pathlib import PurePath
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.document import Document
from app.processors.extract import ExtractionFailure, extract
from app.services import records
from app.storage.local import LocalFileStore

ALLOWED = {
    ".pdf": ("application/pdf",),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/zip"),
    ".txt": ("text/plain",),
}


def validate_upload(name: str | None, mime_type: str | None, data: bytes, maximum: int) -> tuple[str, str]:
    safe_name = (name or "").replace("\\", "/").split("/")[-1]
    extension = PurePath(safe_name).suffix.lower()
    if extension not in ALLOWED:
        raise HTTPException(415, "Supported formats are PDF, DOCX and TXT.")
    if not data:
        raise HTTPException(422, "The file is empty.")
    if len(data) > maximum:
        raise HTTPException(413, "The file is too large.")
    if mime_type and mime_type not in (*ALLOWED[extension], "application/octet-stream"):
        raise HTTPException(415, "The file type does not match its extension.")
    if extension == ".pdf" and not data.startswith(b"%PDF-"):
        raise HTTPException(415, "The file is not a PDF.")
    if extension == ".docx" and not data.startswith(b"PK\x03\x04"):
        raise HTTPException(415, "The file is not a DOCX.")
    if extension == ".txt" and (b"\x00" in data or not any(byte > 32 for byte in data)):
        raise HTTPException(415, "The file is not readable text.")
    return safe_name[:255], extension


def save_and_process(
    session: Session,
    workspace_id: UUID,
    store: LocalFileStore,
    name: str,
    extension: str,
    mime_type: str,
    data: bytes,
) -> Document:
    reference = store.save(data, extension)
    try:
        record = records.create_document(
            session,
            workspace_id,
            original_filename=name,
            filename=reference,
            file_extension=extension.lstrip("."),
            mime_type=mime_type,
            file_size=len(data),
            storage_reference=reference,
            status="uploaded",
        )
        session.commit()
    except Exception:
        session.rollback()
        store.delete(reference)
        raise

    records.update_document(session, record, status="processing")
    session.commit()
    try:
        result = extract(extension, data)
        records.update_document(
            session, record, status="completed", extracted_text=result.text,
            extraction_metadata={"pages": result.pages},
            processed_at=datetime.now(timezone.utc), error_code=None, error_detail=None,
        )
    except ExtractionFailure as error:
        records.update_document(
            session, record, status="failed", error_code=error.code,
            error_detail=str(error), processed_at=datetime.now(timezone.utc),
        )
    session.commit()
    return record
