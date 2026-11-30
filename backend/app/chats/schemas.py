from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class FileSchema(BaseModel):
    id: str
    name: str
    url: str


class MessageBase(BaseModel):
    sender_role: str = Field(..., pattern="^(user|assistant)$")
    text: str
    files: Optional[List[FileSchema]] = None


class MessageCreate(MessageBase):
    pass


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


class ChatListOut(BaseModel):
    id: UUID
    is_favorite: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True