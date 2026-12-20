import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.status import (
    HTTP_200_OK,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_503_SERVICE_UNAVAILABLE,
)

from app.chats.router import router
from app.chats.schemas import MAX_GUEST_MESSAGE_LENGTH


def test_guest_reply_without_account_database_or_storage():
    app = FastAPI()
    app.include_router(router)
    ask = AsyncMock(return_value={"answer": "OK"})
    app.state.brain = SimpleNamespace(ask=ask)
    history = [{"role": "user", "text": "Hello"}]
    with TestClient(app) as client:
        response = client.post(
            "/api/chats/guest",
            data={"text": "Explain", "language": "en", "history": json.dumps(history)},
            files={"files": ("plan.txt", b"lesson", "text/plain")},
        )
        assert response.status_code == HTTP_200_OK, response.text
        assert response.json()["data"]["sender_role"] == "assistant"
        assert response.json()["data"]["text"] == "OK"
        ask.assert_awaited_once_with(
            query="Explain", chat_history=history, default_language="en",
            attached_files=[{"name": "plan.txt", "content": "lesson"}],
        )
        assert client.post("/api/chats/guest", data={"text": "Hello"}).status_code == HTTP_200_OK


def test_guest_rejects_invalid_input():
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        for data in [
            {"text": " "},
            {"text": "x" * (MAX_GUEST_MESSAGE_LENGTH + 1)},
            {"text": "Hi", "history": '[{"role":"system","text":"x"}]'},
            {"text": "Hi", "history": json.dumps([{"role": "user", "text": "x"}] * 11)},
        ]:
            response = client.post("/api/chats/guest", data=data)
            assert response.status_code == HTTP_422_UNPROCESSABLE_CONTENT
        response = client.post("/api/chats/guest", data={"text": "Hi"})
        assert response.status_code == HTTP_503_SERVICE_UNAVAILABLE
