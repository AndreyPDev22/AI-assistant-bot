from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from . import models, schemas


def get_chats(db: Session, user_id: UUID) -> List[models.Chat]:
    result = db.execute(
        select(models.Chat)
        .where(models.Chat.user_id == user_id)
        .options(selectinload(models.Chat.messages))
        .order_by(models.Chat.updated_at.desc())
    )
    return list(result.scalars().all())


def create_chat(
    db: Session, user_id: UUID, chat_in: schemas.ChatCreate | None = None
) -> models.Chat:
    chat = models.Chat(
        user_id=user_id,
        is_favorite=chat_in.is_favorite if chat_in else False,
        messages=[],
    )
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


def get_chat_with_messages(
    db: Session, user_id: UUID, chat_id: UUID
) -> Optional[models.Chat]:
    result = db.execute(
        select(models.Chat)
        .where(models.Chat.id == chat_id, models.Chat.user_id == user_id)
        .options(selectinload(models.Chat.messages))
    )
    return result.scalar_one_or_none()


def add_message(
    db: Session, chat_id: UUID, message_in: schemas.MessageCreate
) -> models.Message:
    message = models.Message(
        chat_id=chat_id,
        sender_role=message_in.sender_role,
        text=message_in.text,
        files=[f.model_dump() for f in message_in.files] if message_in.files else None,
    )
    db.add(message)
    db.execute(
        update(models.Chat)
        .where(models.Chat.id == chat_id)
        .values(updated_at=func.now())
    )
    db.commit()
    db.refresh(message)
    return message


def toggle_favorite(
    db: Session, user_id: UUID, chat_id: UUID
) -> Optional[models.Chat]:
    chat = get_chat_with_messages(db, user_id, chat_id)
    if not chat:
        return None
    chat.is_favorite = not chat.is_favorite
    db.commit()
    db.refresh(chat)
    return get_chat_with_messages(db, user_id, chat_id)


def delete_chat(db: Session, user_id: UUID, chat_id: UUID) -> bool:
    chat = get_chat_with_messages(db, user_id, chat_id)
    if not chat:
        return False
    db.delete(chat)
    db.commit()
    return True