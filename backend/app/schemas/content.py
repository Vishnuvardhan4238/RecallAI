from uuid import UUID

from pydantic import BaseModel


class DocumentContent(BaseModel):
    document_id: UUID
    text: str
    pages: list[dict]
