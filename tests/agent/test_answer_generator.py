import pytest
from langchain_core.messages import AIMessage

from app.agent.answer_generator import (
    AnswerGenerator,
    build_answer_generation_prompt,
    parse_answer_generation_response,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_build_answer_generation_prompt_contains_result():
    prompt = build_answer_generation_prompt(
        {
            "question": "查询华东地区销售额",
            "generated_sql": "SELECT 1",
            "execution_result": [{"sales_amount": 107373}],
            "extra_context": [{"type": "metric_context"}],
            "error": None,
        }
    )

    assert "查询华东地区销售额" in prompt
    assert "SELECT 1" in prompt
    assert "107373" in prompt
    assert "metric_context" in prompt


def test_parse_answer_generation_response_returns_answer():
    answer = parse_answer_generation_response(
        '{"answer": "华东地区销售额为 107,373 元。"}'
    )

    assert answer == "华东地区销售额为 107,373 元。"


def test_parse_answer_generation_response_rejects_invalid_json():
    with pytest.raises(ValueError):
        parse_answer_generation_response("not json")


def test_answer_generator_uses_chat_model():
    chat_model = FakeChatModel('{"answer": "查询完成。"}')
    generator = AnswerGenerator(chat_model=chat_model)

    answer = generator.generate({"question": "查询销售额"})

    assert answer == "查询完成。"
    assert chat_model.messages is not None
