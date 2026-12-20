import zipfile
from functools import cache
from io import BytesIO
from threading import Lock
from typing import List, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_413_CONTENT_TOO_LARGE

from app.core.storage import S3PhotoStorage

from . import models, schemas
from .converter import MAX_FILE_SIZE, file_to_str, get_file_group, get_file_type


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


def get_chat_with_messages(db: Session, user_id: UUID, chat_id: UUID) -> Optional[models.Chat]:
    result = db.execute(
        select(models.Chat)
        .where(models.Chat.id == chat_id, models.Chat.user_id == user_id)
        .options(selectinload(models.Chat.messages))
    )
    return result.scalar_one_or_none()


def add_message(
    db: Session,
    chat_id: UUID,
    message_in: schemas.MessageCreate,
    attachments: list[models.Attachment] | None = None,
) -> models.Message:
    message = models.Message(
        chat_id=chat_id,
        attachments=attachments or [],
        sender_role=message_in.sender_role,
        text=message_in.text,
        files=[f.model_dump() for f in message_in.files] if message_in.files else None,
    )
    db.add(message)
    db.execute(update(models.Chat).where(models.Chat.id == chat_id).values(updated_at=func.now()))
    db.commit()
    return message


def toggle_favorite(db: Session, user_id: UUID, chat_id: UUID) -> Optional[models.Chat]:
    chat = get_chat_with_messages(db, user_id, chat_id)
    if not chat:
        return None
    chat.is_favorite = not chat.is_favorite
    db.commit()
    db.refresh(chat)
    return get_chat_with_messages(db, user_id, chat_id)


_model_lock = Lock()
_pdf_lock = Lock()


@cache
def get_reader():
    import easyocr

    return easyocr.Reader(["ru", "en"], gpu=False)


@cache
def get_audio_model():
    from faster_whisper import WhisperModel

    return WhisperModel("base", device="cpu", compute_type="int8")


def extract_text(upload: UploadFile, data: bytes) -> str:
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(HTTP_413_CONTENT_TOO_LARGE, "Размер файла превышает 10 МБ!")
    group = get_file_group(get_file_type(upload))
    if group in {"docx", "pptx", "sheet", "odt"}:
        try:
            with zipfile.ZipFile(BytesIO(data)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 64 * 1024 * 1024:
                    raise HTTPException(
                        HTTP_413_CONTENT_TOO_LARGE, "Слишком большой распакованный документ"
                    )
        except zipfile.BadZipFile as exc:
            raise HTTPException(HTTP_400_BAD_REQUEST, "Не удалось прочитать файл") from exc
    if group == "image":
        with _model_lock:
            return file_to_str(upload, data, image_reader=get_reader())
    if group == "mp3":
        with _model_lock:
            return file_to_str(upload, data, audio_model=get_audio_model())
    if group == "pdf":
        with _pdf_lock:
            return file_to_str(upload, data)
    return file_to_str(upload, data)


def read_upload(upload: UploadFile) -> tuple[str, bytes, str]:
    name = (upload.filename or "").replace("\\", "/").split("/")[-1].strip()
    if not name or len(name) > 255 or any(ord(c) < 32 for c in name):
        raise HTTPException(HTTP_400_BAD_REQUEST, "Недопустимое имя файла")
    data = upload.file.read(MAX_FILE_SIZE + 1)
    if not data:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Пустой файл")
    content = extract_text(upload, data).replace("\x00", "").strip()
    if len(content) > 1_000_000:
        raise HTTPException(HTTP_413_CONTENT_TOO_LARGE, "Слишком много текста в документе")
    return name, data, content


def store_upload(
    storage: S3PhotoStorage, user_id: UUID, chat_id: UUID, upload: UploadFile
) -> models.Attachment:
    name, data, content = read_upload(upload)
    file_id = uuid4()
    key = f"users/{user_id}/chats/{chat_id}/{file_id}"
    storage.put_object(key, data, "application/octet-stream")
    return models.Attachment(id=file_id, name=name, storage_key=key, content=content)


def recent_files(db: Session, chat_id: UUID, limit: int) -> list[dict]:
    rows = db.execute(
        select(models.Attachment.name, models.Attachment.content)
        .join(models.Message)
        .where(models.Message.chat_id == chat_id, models.Attachment.content != "")
        .order_by(models.Message.created_at.desc(), models.Attachment.id)
        .limit(limit)
    )
    return [{"name": name, "content": content} for name, content in rows]


def delete_chat(db: Session, user_id: UUID, chat_id: UUID, storage: S3PhotoStorage) -> bool:
    chat = get_chat_with_messages(db, user_id, chat_id)
    if not chat:
        return False
    keys = [a.storage_key for message in chat.messages for a in message.attachments]
    db.delete(chat)
    db.commit()
    for key in keys:
        storage.delete_object(key)
    return True
