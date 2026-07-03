import pytest
from langchain_core.messages import AIMessage

from app.agent.intent_recognizer import (
    IntentRecognizer,
    parse_intent_response,
    recognize_intent,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_recognize_intent_detects_sql_query():
    result = recognize_intent("查询华东地区销售额")

    assert result.intent == "sql_query"


def test_recognize_intent_detects_metadata_query():
    result = recognize_intent("销售额是什么意思")

    assert result.intent == "metadata_query"
    assert result.answer


def test_recognize_intent_detects_chitchat():
    result = recognize_intent("你好")

    assert result.intent == "chitchat"
    assert result.answer


def test_recognize_intent_detects_unsupported():
    result = recognize_intent("帮我写一首诗")

    assert result.intent == "unsupported"
    assert result.answer


def test_intent_recognizer_uses_llm_fallback():
    recognizer = IntentRecognizer(
        chat_model=FakeChatModel(
            '{"intent": "metadata_query", "confidence": 0.7, "reason": "询问字段", "answer": "这是元数据问题。"}'
        )
    )

    result = recognizer.recognize("字段说明")

    assert result.intent == "metadata_query"
    assert result.answer == "这是元数据问题。"


def test_parse_intent_response_rejects_invalid_json():
    with pytest.raises(ValueError):
        parse_intent_response("not json")


def test_parse_intent_response_rejects_unknown_intent():
    with pytest.raises(ValueError):
        parse_intent_response(
            '{"intent": "other", "confidence": 0.1, "reason": "", "answer": null}'
        )
