import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status

from app.auth.dependencies import get_current_user
from app.core.database import DBSession
from app.core.schemas import Envelope
from app.users.models import User
from . import models, schemas, service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chats", tags=["chats"])


async def _generate_ai_reply(
    chat_id: UUID,
    query: str,
    history: list[dict],
    attached_files: list[dict] | None,
    brain,
    session_factory,
) -> None:
    try:
        ai_result = await brain.ask(
            query=query,
            chat_history=history,
            attached_files=attached_files,
        )
        files = None
        if ai_result.get("status") == "answered" and ai_result.get("source_url"):
            files = [
                schemas.FileSchema(
                    id=str(ai_result.get("used_file_id") or "source"),
                    name=ai_result.get("used_file_name") or "Источник",
                    url=ai_result["source_url"],
                )
            ]
        reply_in = schemas.MessageCreate(
            sender_role="assistant",
            text=ai_result.get("answer") or "Не удалось сформировать ответ.",
            files=files,
        )
    except Exception:
        logger.exception("Ошибка при генерации ответа AIBrain")
        reply_in = schemas.MessageCreate(
            sender_role="assistant",
            text="Извините, сервис ИИ сейчас перегружен. Попробуйте задать вопрос ещё раз через пару секунд.",
            files=None,
        )

    with session_factory() as bg_db:
        if bg_db.get(models.Chat, chat_id):
            service.add_message(bg_db, chat_id, reply_in)


@router.get("", response_model=Envelope[List[schemas.ChatOut]])
def list_chats(
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    return Envelope(data=service.get_chats(db, current_user.id))


@router.post("", response_model=Envelope[schemas.ChatOut], status_code=status.HTTP_201_CREATED)
def create_chat(
    db: DBSession,
    chat_in: schemas.ChatCreate | None = None,
    current_user: User = Depends(get_current_user),
):
    return Envelope(data=service.create_chat(db, current_user.id, chat_in))


@router.get("/{chat_id}/messages", response_model=Envelope[List[schemas.MessageOut]])
def get_chat_messages(
    chat_id: UUID,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    chat = service.get_chat_with_messages(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    ordered = sorted(chat.messages, key=lambda m: m.created_at)
    return Envelope(data=ordered)


@router.post("/{chat_id}/messages", response_model=Envelope[schemas.MessageOut], status_code=status.HTTP_201_CREATED)
def add_message(
    chat_id: UUID,
    message_in: schemas.MessageCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    chat = service.get_chat_with_messages(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    history = [
        {"role": m.sender_role, "text": m.text}
        for m in sorted(chat.messages, key=lambda m: m.created_at)[-10:]
    ]

    user_message = service.add_message(db, chat_id, message_in)

    brain = getattr(request.app.state, "brain", None)
    if message_in.sender_role == "user" and brain is not None:
        attached_files = (
            [f.model_dump() for f in message_in.attached_files]
            if message_in.attached_files
            else None
        )
        background_tasks.add_task(
            _generate_ai_reply,
            chat_id=chat_id,
            query=message_in.text,
            history=history,
            attached_files=attached_files,
            brain=brain,
            session_factory=request.app.state.session_factory,
        )

    return Envelope(data=user_message)


@router.patch("/{chat_id}/favorite", response_model=Envelope[schemas.ChatOut])
def toggle_favorite(
    chat_id: UUID,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    chat = service.toggle_favorite(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return Envelope(data=chat)


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(
    chat_id: UUID,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    deleted = service.delete_chat(db, current_user.id, chat_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chat not found")
    return None