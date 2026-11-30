from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

Summary = Literal["quick", "detailed", "sections", "takeaways", "concepts", "actions", "executive"]


class Turn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    request_id: UUID
    after: UUID | None = None
    query: str = Field(min_length=1, max_length=2000)
    mode: Literal["question", "summary", "compare", "general"] = "question"
    document_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=50)
    project_id: UUID | None = None
    summary_type: Summary = "quick"
    regenerate: bool = False

    @model_validator(mode="after")
    def validate_selection(self):
        if self.document_ids and len(set(self.document_ids)) != len(self.document_ids):
            raise ValueError("Select each document once.")
        if self.mode == "summary" and len(self.document_ids or []) != 1:
            raise ValueError("Select one document for a summary.")
        if self.mode == "compare" and self.document_ids and len(self.document_ids) < 2:
            raise ValueError("Select at least two documents for comparison.")
        if self.mode == "general" and self.document_ids:
            raise ValueError("General knowledge uses no documents.")
        return self
