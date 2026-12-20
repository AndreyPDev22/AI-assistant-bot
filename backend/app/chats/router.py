import asyncio
import logging
from collections.abc import Sequence
from typing import List, Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from starlette.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_404_NOT_FOUND,
    HTTP_413_CONTENT_TOO_LARGE,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_503_SERVICE_UNAVAILABLE,
)

from app.core.database import DBSession
from app.core.schemas import Envelope
from app.core.storage import PhotoStorage

from app.auth.dependencies import get_current_user

from app.users.models import User

from . import models, schemas, service

MAX_ATTACHMENTS = 5
logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chats", tags=["chats"])


async def _build_reply(
    query: str,
    history: list[dict],
    attached_files: list[dict] | None,
    default_language: str,
    brain,
) -> schemas.MessageCreate:
    try:
        ai_result = await brain.ask(
            query=query,
            chat_history=history,
            attached_files=attached_files,
            default_language=default_language,
        )
        files = None
        if ai_result.get("status") == "answered" and ai_result.get("source_url"):
            files = [
                schemas.FileSchema(
                    id=str(ai_result.get("used_file_id") or "source"),
                    name=ai_result.get("source_label") or "📎",
                    url=ai_result["source_url"],
                )
            ]
        reply_in = schemas.MessageCreate(
            sender_role="assistant",
            text=ai_result.get("answer") or {
                "ru": "Не удалось сформировать ответ.",
                "en": "Unable to generate a reply.",
                "zh": "无法生成回复。",
            }[default_language],
            files=files,
        )
    except Exception:
        logger.exception("Ошибка при генерации ответа AIBrain")
        reply_in = schemas.MessageCreate(
            sender_role="assistant",
            text={
                "ru": "Сервис ИИ временно недоступен. Попробуйте ещё раз через несколько секунд.",
                "en": "The AI service is temporarily unavailable. Please try again in a few seconds.",
                "zh": "AI 服务暂时不可用，请稍后重试。",
            }[default_language],
            files=None,
        )

    return reply_in


async def _generate_ai_reply(
    chat_id: UUID, query: str, history: list[dict], attached_files: list[dict] | None,
    default_language: str, brain, session_factory,
) -> None:
    reply_in = await _build_reply(query, history, attached_files, default_language, brain)
    with session_factory() as bg_db:
        if bg_db.get(models.Chat, chat_id):
            service.add_message(bg_db, chat_id, reply_in)


@router.post("/guest", response_model=Envelope[schemas.MessageBase], status_code=HTTP_200_OK)
async def guest_reply(
    request: Request,
    text: str = Form("", max_length=schemas.MAX_GUEST_MESSAGE_LENGTH),
    history: str = Form("[]", max_length=100_000),
    language: Literal["ru", "en", "zh"] = Form("ru"),
    files: list[UploadFile] | None = None,
):
    if not text.strip() and not files:
        raise HTTPException(
            HTTP_422_UNPROCESSABLE_CONTENT, "Введите сообщение или прикрепите файл"
        )
    if files and len(files) > MAX_ATTACHMENTS:
        raise HTTPException(HTTP_413_CONTENT_TOO_LARGE, "Можно прикрепить до 5 файлов")
    try:
        entries = TypeAdapter(list[schemas.HistoryEntry]).validate_json(history)
    except ValidationError as exc:
        raise HTTPException(HTTP_422_UNPROCESSABLE_CONTENT, "Некорректная история чата") from exc
    if len(entries) > 10:
        raise HTTPException(HTTP_422_UNPROCESSABLE_CONTENT, "Можно передать до 10 сообщений")

    state = request.app.state
    brain = getattr(state, "brain", None)
    if brain is None:
        raise HTTPException(HTTP_503_SERVICE_UNAVAILABLE, "Сервис ИИ временно недоступен")
    if not hasattr(state, "guest_slots"):
        state.guest_slots = asyncio.Semaphore(4)
    if state.guest_slots.locked():
        raise HTTPException(HTTP_429_TOO_MANY_REQUESTS, "Сервис занят. Попробуйте чуть позже")
    async with state.guest_slots:
        attachments = []
        for upload in files or []:
            name, _, content = await run_in_threadpool(service.read_upload, upload)
            attachments.append({"name": name, "content": content})
        reply = await _build_reply(
            text, [entry.model_dump() for entry in entries], attachments or None, language, brain
        )
        return Envelope(data=reply)


@router.get("", response_model=Envelope[List[schemas.ChatOut]])
def list_chats(
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    return Envelope(data=service.get_chats(db, current_user.id))


@router.post("", response_model=Envelope[schemas.ChatOut], status_code=HTTP_201_CREATED)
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
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Chat not found")
    ordered = sorted(chat.messages, key=lambda m: m.created_at)
    return Envelope(data=ordered)


@router.post(
    "/{chat_id}/messages",
    response_model=Envelope[schemas.MessageOut],
    status_code=HTTP_201_CREATED,
)
def add_message(
    chat_id: UUID,
    message_in: schemas.MessageCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    return _submit(chat_id, message_in, background_tasks, request, db, current_user)


@router.post(
    "/{chat_id}/messages/upload",
    response_model=Envelope[schemas.MessageOut],
    status_code=HTTP_201_CREATED,
)
def upload_message(
    chat_id: UUID,
    files: list[UploadFile],
    background_tasks: BackgroundTasks,
    request: Request,
    db: DBSession,
    text: str = Form(""),
    current_user: User = Depends(get_current_user),
):
    if len(files) > MAX_ATTACHMENTS:
        raise HTTPException(HTTP_413_CONTENT_TOO_LARGE, "Можно прикрепить до 5 файлов")
    return _submit(
        chat_id,
        schemas.MessageCreate(text=text),
        background_tasks,
        request,
        db,
        current_user,
        files,
    )


def _submit(
    chat_id: UUID,
    message_in: schemas.MessageCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: DBSession,
    current_user: User,
    uploads: Sequence[UploadFile] = (),
):
    chat = service.get_chat_with_messages(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Chat not found")

    history = [
        {"role": m.sender_role, "text": m.text}
        for m in sorted(chat.messages, key=lambda m: m.created_at)[-10:]
    ]

    storage = request.app.state.photo_storage
    attachments = []
    metadata = []
    attached_files = [f.model_dump() for f in message_in.attached_files or []]
    brain = getattr(request.app.state, "brain", None)
    if brain and not uploads and not attached_files:
        attached_files = [
            {**file, "previous": True}
            for file in service.recent_files(db, chat_id, MAX_ATTACHMENTS)
        ]

    try:
        for upload in uploads:
            attachment = service.store_upload(storage, current_user.id, chat_id, upload)
            attachments.append(attachment)
            metadata.append(
                schemas.FileSchema(
                    id=str(attachment.id),
                    name=attachment.name,
                    url=f"/api/chats/{chat_id}/files/{attachment.id}",
                )
            )
            attached_files.append({"name": attachment.name, "content": attachment.content})
        if metadata:
            message_in.files = metadata
        user_message = service.add_message(db, chat_id, message_in, attachments)
    except Exception:
        db.rollback()
        for attachment in attachments:
            storage.delete_object(attachment.storage_key)
        raise

    if message_in.sender_role == "user" and brain is not None:
        background_tasks.add_task(
            _generate_ai_reply,
            chat_id=chat_id,
            query=message_in.text,
            history=history,
            attached_files=attached_files or None,
            default_language=current_user.language,
            brain=brain,
            session_factory=request.app.state.session_factory,
        )

    return Envelope(data=user_message)


@router.get("/{chat_id}/files/{file_id}")
def download_file(
    chat_id: UUID,
    file_id: UUID,
    db: DBSession,
    storage: PhotoStorage,
    current_user: User = Depends(get_current_user),
):
    attachment = db.scalar(
        select(models.Attachment)
        .join(models.Message)
        .join(models.Chat)
        .where(
            models.Attachment.id == file_id,
            models.Chat.id == chat_id,
            models.Chat.user_id == current_user.id,
        )
    )
    if not attachment:
        raise HTTPException(HTTP_404_NOT_FOUND, "Файл не найден")
    return Response(
        storage.read_object(attachment.storage_key),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(attachment.name, safe='')}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch("/{chat_id}/favorite", response_model=Envelope[schemas.ChatOut])
def toggle_favorite(
    chat_id: UUID,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    chat = service.toggle_favorite(db, current_user.id, chat_id)
    if not chat:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Chat not found")
    return Envelope(data=chat)


@router.delete("/{chat_id}", status_code=HTTP_204_NO_CONTENT)
def delete_chat(
    storage: PhotoStorage,
    chat_id: UUID,
    db: DBSession,
    current_user: User = Depends(get_current_user),
):
    deleted = service.delete_chat(db, current_user.id, chat_id, storage)
    if not deleted:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Chat not found")
    return None
