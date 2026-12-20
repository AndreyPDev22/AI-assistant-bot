import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ai.brain import AIBrain


@pytest.fixture
def brain():
    return AIBrain(api_key="test", retriever=AsyncMock())


@pytest.mark.parametrize("caption", ["", "Ответь на вопрос из файла"])
def test_file_question_reaches_search_and_answer(brain, caption):
    question = "Как получить стипендию?"
    docs = [{"id": "1", "content": "Правила назначения стипендии"}]
    brain.retriever.search.return_value = docs
    brain._generate_with_retry = AsyncMock(side_effect=[
        SimpleNamespace(text='["стипендия"]'),
        SimpleNamespace(text='{"status":"answered","used_file_id":"1"}'),
    ])
    asyncio.run(brain.ask(caption, attached_files=[{"content": question}]))
    rewrite, answer = brain._generate_with_retry.await_args_list
    data = json.loads(rewrite.kwargs["contents"])
    assert data["user_attached_files"][0]["content"] == question
    assert data["query"] == caption
    brain.retriever.search.assert_awaited_once_with(["стипендия"])
    assert json.loads(answer.kwargs["contents"])["documents"] == docs


@pytest.mark.parametrize("failure", [RuntimeError(), SimpleNamespace(text="invalid"),
                                     SimpleNamespace(text=None)])
def test_rewrite_failure(brain, failure):
    brain._generate_with_retry = AsyncMock(side_effect=[failure, failure])
    assert asyncio.run(brain._build_search_queries("Вход в ЛМС", [])) == ["Вход в ЛМС"]
    files = [{"content": "Заголовок\nКогда сессия?"}]
    assert asyncio.run(brain._build_search_queries("", [], files)) == ["Когда сессия?"]


def test_skip_search_and_previous_files(brain):
    brain._generate_with_retry = AsyncMock(return_value=SimpleNamespace(text="[]"))
    files = [{"content": "Что такое ЛМС?", "previous": True}]
    assert asyncio.run(brain._build_search_queries("", [], files)) == []
    brain._generate_with_retry.assert_not_awaited()
    assert asyncio.run(brain._build_search_queries("Перескажи файл", [], files)) == []
    data = json.loads(brain._generate_with_retry.await_args.kwargs["contents"])
    assert data["user_attached_files"] == files


def test_unreadable_file(brain):
    brain._generate_with_retry = AsyncMock()
    result = asyncio.run(brain.ask("", attached_files=[{"content": "  "}]))
    assert "распознать" in result["answer"]
    brain.retriever.search.assert_not_awaited()
    brain._generate_with_retry.assert_not_awaited()


@pytest.mark.parametrize("query,language", [
    ("Where is the library?", "ru"),
    ("图书馆在哪里？", "en"),
    ("Где библиотека?", "zh"),
    ("LMS", "zh"),
])
def test_answer_language_context(brain, query, language):
    brain._generate_with_retry = AsyncMock(return_value=SimpleNamespace(text="{}"))
    asyncio.run(brain.ask(query, documents=[], default_language=language))
    call = brain._generate_with_retry.await_args.kwargs
    payload = json.loads(call["contents"])
    assert payload["query"] == query
    assert payload["default_language"] == language
    assert "на языке текущего вопроса" in call["config"].system_instruction
    assert "ответ на русском языке" not in call["config"].system_instruction


@pytest.mark.parametrize("query", ["привет", "Когда начинается сессия?", "А где это узнать?", "LMS"])
def test_repeated_language_switches(brain, query):
    history = []
    brain._generate_with_retry = AsyncMock(return_value=SimpleNamespace(text='{"answer":"model"}'))
    for language in ("zh", "en", "ru", "en", "zh"):
        brain._generate_with_retry.reset_mock()
        result = asyncio.run(brain.ask(
            query, documents=[], chat_history=history, default_language=language
        ))
        brain._generate_with_retry.assert_awaited_once()
        call = brain._generate_with_retry.await_args.kwargs
        assert f"Текущий язык профиля: {language}." in call["config"].system_instruction
        assert json.loads(call["contents"])["chat_history"] == history
        assert result["answer"] == "model"
        history.append({"role": "user", "text": query})
        history.append({"role": "assistant", "text": result["answer"]})


def test_source_uses_answer_language(brain):
    label = "Source: Library rules"
    response = {
        "status": "answered", "answer": "See the rules.", "used_file_id": "1",
        "used_file_name": "Правила.pdf", "source_label": label,
    }
    brain._generate_with_retry = AsyncMock(return_value=SimpleNamespace(text=json.dumps(response)))
    docs = [{"id": "1", "title": "Правила библиотеки", "source_url": "https://example.org"}]
    result = asyncio.run(brain.ask("What are the rules?", documents=docs, default_language="ru"))
    assert result["answer"] == "See the rules.\n\n[Source: Library rules](https://example.org)"
    assert result["source_label"] == label
    assert result["used_file_name"] == "Правила.pdf"


@pytest.mark.parametrize("used_id", [None, "unknown"])
def test_no_fallback_to_unrelated_document(brain, used_id):
    response = {"status": "answered", "answer": "https://mosrasp.ru/", "used_file_id": used_id}
    brain._generate_with_retry = AsyncMock(return_value=SimpleNamespace(text=json.dumps(response)))
    docs = [{"id": "1", "title": "АНГЛИЙСКИЙ ЯЗЫК", "source_url": "https://example.org"}]
    result = asyncio.run(brain.ask("Где расписание?", documents=docs))
    assert result["answer"] == response["answer"]
    assert result["source_url"] is None
    assert result["used_file_id"] is None


def test_file_only_language(brain):
    brain._generate_with_retry = AsyncMock(return_value=SimpleNamespace(text="{}"))
    files = [{"content": "Where is the library?"}]
    asyncio.run(brain.ask("", documents=[], attached_files=files, default_language="zh"))
    data = json.loads(brain._generate_with_retry.await_args.kwargs["contents"])
    assert data["default_language"] == "zh"
    assert data["user_attached_files"][0]["content"] == files[0]["content"]
    result = asyncio.run(brain.ask("", attached_files=[{"content": ""}], default_language="zh"))
    assert "无法识别" in result["answer"]
