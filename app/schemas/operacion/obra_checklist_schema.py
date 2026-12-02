from datetime import datetime
from typing import List, Literal, Optional

from pydantic import Field

from app.schemas.base import BaseCreateSchema, BaseSchema

ChecklistStatus = Literal["pending", "progress", "done"]


class ChecklistUpdate(BaseCreateSchema):
    status: ChecklistStatus
    note: Optional[str] = Field(default=None, max_length=2000)


class ChecklistNoteResponse(BaseSchema):
    id: int
    body: str
    status: ChecklistStatus
    created_by_name: str
    created_at: datetime


class ChecklistItemResponse(BaseSchema):
    id: int
    code: str
    label: str
    name: str
    status: ChecklistStatus
    notes: List[ChecklistNoteResponse] = Field(default_factory=list)


class ChecklistResponse(BaseSchema):
    items: List[ChecklistItemResponse]
