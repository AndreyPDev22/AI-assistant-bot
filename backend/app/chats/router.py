from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.core.database import get_db
from app.users.models import User
from . import schemas, service

router = APIRouter(prefix="/api/chats", tags=["chats"])


@router.get("/", response_model=List[schemas.ChatListOut])
async def list_chats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_chats(db, current_user.id)


@router.post("/", response_model=schemas.ChatOut, status_code=status.HTTP_201_CREATED)
async def create_chat(
    chat_in: schemas.ChatCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.create_chat(db, current_user.id, chat_in)


@router.get("/{chat_id}/messages", response_model=schemas.ChatOut)
async def get_chat_messages(
    chat_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    chat = await service.get_chat_with_messages(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@router.post("/{chat_id}/messages", response_model=schemas.MessageOut, status_code=status.HTTP_201_CREATED)
async def add_message(
    chat_id: UUID,
    message_in: schemas.MessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Проверяем, что чат принадлежит пользователю
    chat = await service.get_chat_with_messages(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return await service.add_message(db, chat_id, message_in)


@router.patch("/{chat_id}/favorite", response_model=schemas.ChatOut)
async def toggle_favorite(
    chat_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    chat = await service.toggle_favorite(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(
    chat_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await service.delete_chat(db, current_user.id, chat_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chat not found")
    return None