from datetime import datetime
from typing import List, Optional

from pydantic import Field

from app.schemas.base import BaseCreateSchema, BaseResponseSchema, BaseSchema


class NoteCreate(BaseCreateSchema):
    body: str = Field(..., min_length=1, max_length=4000)
    obra_id: Optional[int] = None
    target_user_ids: List[int] = Field(default_factory=list)


class NotePerson(BaseSchema):
    user_id: int
    user_name: str


class NoteViewItem(BaseSchema):
    user_id: int
    user_name: str
    viewed_at: datetime


class NoteResponse(BaseResponseSchema):
    body: str
    obra_id: Optional[int] = None
    obra_name: Optional[str] = None
    created_by_name: str
    created_at: datetime
    targets: List[NotePerson] = Field(default_factory=list)
    views: List[NoteViewItem] = Field(default_factory=list)
    pending_names: List[str] = Field(default_factory=list)


class PendingNoteResponse(BaseResponseSchema):
    body: str
    obra_id: Optional[int] = None
    obra_name: Optional[str] = None
    created_by_name: str
    created_at: datetime
    audience: str
    directed_to_you: bool


class NoteCountItem(BaseSchema):
    obra_id: int
    count: int


class NoteOptionsUser(BaseSchema):
    id: int
    name: str
    username: str


class NoteOptionsObra(BaseSchema):
    id: int
    name: str


class NoteOptionsResponse(BaseSchema):
    users: List[NoteOptionsUser]
    obras: List[NoteOptionsObra]
