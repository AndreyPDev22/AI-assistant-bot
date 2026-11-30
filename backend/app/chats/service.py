from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import models, schemas


async def get_chats(db: AsyncSession, user_id: UUID) -> List[models.Chat]:
    result = await db.execute(
        select(models.Chat)
        .where(models.Chat.user_id == user_id)
        .order_by(models.Chat.updated_at.desc())
    )
    return result.scalars().all()


async def create_chat(db: AsyncSession, user_id: UUID, chat_in: schemas.ChatCreate) -> models.Chat:
    chat = models.Chat(user_id=user_id, is_favorite=chat_in.is_favorite)
    db.add(chat)
    await db.commit()
    await db.refresh(chat)
    return chat


async def get_chat_with_messages(
    db: AsyncSession, user_id: UUID, chat_id: UUID
) -> Optional[models.Chat]:
    result = await db.execute(
        select(models.Chat)
        .where(models.Chat.id == chat_id, models.Chat.user_id == user_id)
        .options(selectinload(models.Chat.messages))
    )
    return result.scalar_one_or_none()


async def add_message(
    db: AsyncSession, chat_id: UUID, message_in: schemas.MessageCreate
) -> models.Message:
    message = models.Message(
        chat_id=chat_id,
        sender_role=message_in.sender_role,
        text=message_in.text,
        files=[f.dict() for f in message_in.files] if message_in.files else None,
    )
    db.add(message)
    await db.execute(
        update(models.Chat)
        .where(models.Chat.id == chat_id)
        .values(updated_at=func.now())
    )
    await db.commit()
    await db.refresh(message)
    return message


async def toggle_favorite(
    db: AsyncSession, user_id: UUID, chat_id: UUID
) -> Optional[models.Chat]:
    chat = await get_chat_with_messages(db, user_id, chat_id)
    if not chat:
        return None
    chat.is_favorite = not chat.is_favorite
    await db.commit()
    await db.refresh(chat)
    return chat


async def delete_chat(db: AsyncSession, user_id: UUID, chat_id: UUID) -> bool:
    chat = await get_chat_with_messages(db, user_id, chat_id)
    if not chat:
        return False
    await db.delete(chat)
    await db.commit()
    return True