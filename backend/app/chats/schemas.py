from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

MAX_GUEST_MESSAGE_LENGTH = 8000


class HistoryEntry(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=MAX_GUEST_MESSAGE_LENGTH)


class FileSchema(BaseModel):
    id: str
    name: str
    url: str


class AttachedFileTextSchema(BaseModel):
    name: str
    content: str


class MessageBase(BaseModel):
    sender_role: str = Field(default="user", pattern="^(user|assistant)$")
    text: str
    files: Optional[List[FileSchema]] = None


class MessageCreate(MessageBase):
    attached_files: Optional[List[AttachedFileTextSchema]] = None


class MessageOut(MessageBase):
    id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class ChatBase(BaseModel):
    is_favorite: bool = False


class ChatCreate(ChatBase):
    pass


class ChatOut(BaseModel):
    id: UUID
    messages: List[MessageOut] = []
    created_at: datetime
    updated_at: datetime
    is_favorite: bool

    class Config:
        from_attributes = True
