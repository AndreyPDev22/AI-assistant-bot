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
