import pytest
from langchain_core.messages import AIMessage

from app.agent.sql_corrector import (
    SqlCorrector,
    build_sql_correction_prompt,
    parse_sql_correction_response,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_build_sql_correction_prompt_contains_error_and_context():
    prompt = build_sql_correction_prompt(
        {
            "question": "查询销售额",
            "generated_sql": "DELETE FROM fact_order",
            "sql_validation_error": "Only SELECT statements are allowed",
            "extra_context": [{"type": "sql_policy"}],
        }
    )

    assert "查询销售额" in prompt
    assert "DELETE FROM fact_order" in prompt
    assert "Only SELECT statements are allowed" in prompt
    assert "sql_policy" in prompt


def test_parse_sql_correction_response_returns_sql():
    assert parse_sql_correction_response('{"sql": "SELECT 1", "reason": "ok"}') == (
        "SELECT 1"
    )


def test_parse_sql_correction_response_rejects_invalid_json():
    with pytest.raises(ValueError):
        parse_sql_correction_response("not json")


def test_sql_corrector_uses_chat_model():
    chat_model = FakeChatModel('{"sql": "SELECT 1", "reason": "fixed"}')
    corrector = SqlCorrector(chat_model=chat_model)

    sql = corrector.correct({"question": "查询销售额"})

    assert sql == "SELECT 1"
    assert chat_model.messages is not None
