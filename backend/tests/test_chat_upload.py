from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import boto3
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from moto import mock_aws
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.status import (
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_404_NOT_FOUND,
    HTTP_413_CONTENT_TOO_LARGE,
    HTTP_415_UNSUPPORTED_MEDIA_TYPE,
)

from app.core.storage import S3PhotoStorage

from app.auth.dependencies import get_current_user

from app.chats.models import Attachment, Chat, Message
from app.chats.router import router


@pytest.fixture
def chat_api():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    for table in (Chat, Message, Attachment):
        table.__table__.create(engine)
    app = FastAPI()
    app.include_router(router)
    user = SimpleNamespace(id=uuid4(), language="en")
    app.dependency_overrides[get_current_user] = lambda: user
    app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
    ask = AsyncMock(return_value={"answer": "OK"})
    app.state.brain = SimpleNamespace(ask=ask)
    with mock_aws(), TestClient(app) as client:
        storage = S3PhotoStorage(SimpleNamespace(s3_bucket="chat-files"))
        storage._client = boto3.client("s3", region_name="us-east-1")
        storage.client.create_bucket(Bucket="chat-files")
        app.state.photo_storage = storage
        chat = client.post("/api/chats").json()["data"]
        yield client, "/api/chats/" + chat["id"], user, ask, storage.client
        storage.close()
    engine.dispose()


def test_upload_and_followup(chat_api):
    client, path, user, ask, s3 = chat_api
    upload = ("план.txt", b"lesson", "text/plain")
    result = client.post(path + "/messages/upload", files={"files": upload})
    assert result.status_code == HTTP_201_CREATED, result.text
    expected = [{"name": upload[0], "content": "lesson"}]
    assert ask.await_args.kwargs["default_language"] == "en"
    assert ask.await_args.kwargs["attached_files"] == expected
    url = result.json()["data"]["files"][0]["url"]
    assert "lesson" not in client.get(path + "/messages").text
    assert client.get(url).content == upload[1]
    user.language = "zh"
    client.post(path + "/messages", json={"text": "Explain"})
    assert ask.await_args.kwargs["default_language"] == "zh"
    assert ask.await_args.kwargs["attached_files"] == [{**expected[0], "previous": True}]
    client.post(path + "/messages/upload", files={"files": ("new.txt", b"new", "text/plain")})
    assert ask.await_args.kwargs["attached_files"] == [{"name": "new.txt", "content": "new"}]
    other = client.post("/api/chats").json()["data"]["id"]
    client.post(f"/api/chats/{other}/messages", json={"text": "Other"})
    assert ask.await_args.kwargs["attached_files"] is None
    owner = user.id
    user.id = uuid4()
    assert client.get(url).status_code == HTTP_404_NOT_FOUND
    assert (
        client.post(path + "/messages/upload", files={"files": upload}).status_code
        == HTTP_404_NOT_FOUND
    )
    user.id = owner
    assert client.delete(path).status_code == HTTP_204_NO_CONTENT
    assert client.get(url).status_code == HTTP_404_NOT_FOUND
    assert not s3.list_objects_v2(Bucket="chat-files")["KeyCount"]


def test_failed_batch_leaves_no_objects(chat_api):
    client, path, _, ask, s3 = chat_api
    valid = ("files", ("valid.txt", b"ok", "text/plain"))
    invalid = ("files", ("bad.bin", b"bad", "application/octet-stream"))
    url = path + "/messages/upload"
    assert client.post(url, files=[valid, invalid]).status_code == HTTP_415_UNSUPPORTED_MEDIA_TYPE
    assert client.post(url, files=[valid] * 6).status_code == HTTP_413_CONTENT_TOO_LARGE
    assert client.get(path + "/messages").json()["data"] == []
    assert not s3.list_objects_v2(Bucket="chat-files")["KeyCount"]
    ask.assert_not_awaited()


def test_document_formats(chat_api):
    from io import BytesIO

    import docx
    import openpyxl
    import pptx
    import pymupdf

    from app.chats.converter import ALLOWED_MIMETYPES

    client, path, _, ask, _ = chat_api
    word = docx.Document()
    word.add_paragraph("lesson")
    sheet = openpyxl.Workbook()
    sheet.active.append(["lesson"])
    slides = pptx.Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "lesson"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "lesson")
        uploads = [("files", ("notes.pdf", pdf.tobytes(), "application/pdf"))]
    for ext, document in (("docx", word), ("xlsx", sheet), ("pptx", slides)):
        buffer = BytesIO()
        document.save(buffer)
        mime = next(key for key, value in ALLOWED_MIMETYPES.items() if value == ext)
        uploads.append(("files", (f"notes.{ext}", buffer.getvalue(), mime)))
    result = client.post(path + "/messages/upload", files=uploads, data={"text": "Explain"})
    assert result.status_code == HTTP_201_CREATED, result.text
    assert len(result.json()["data"]["files"]) == 4
    assert [f["content"] for f in ask.await_args.kwargs["attached_files"]] == ["lesson"] * 4
