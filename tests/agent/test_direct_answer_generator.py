from langchain_core.messages import AIMessage

from app.agent.direct_answer_generator import (
    DirectAnswerGenerator,
    build_direct_answer_prompt,
    parse_direct_answer_response,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_build_direct_answer_prompt_contains_memory_facts():
    prompt = build_direct_answer_prompt(
        {
            "question": "我叫什么名字",
            "intent": "chitchat",
            "intent_reason": "用户询问会话事实",
            "memory_turns": [
                {
                    "question": "我叫小明",
                    "resolved_question": "我叫小明",
                }
            ],
            "memory_context": "第 1 轮：\n- 用户问题：我叫小明",
        }
    )

    assert "我叫什么名字" in prompt
    assert '"user_name": "小明"' in prompt


def test_parse_direct_answer_response_returns_answer():
    answer = parse_direct_answer_response('{"answer": "你叫小明。"}')

    assert answer == "你叫小明。"


def test_parse_direct_answer_response_rejects_invalid_json():
    try:
        parse_direct_answer_response("not json")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_direct_answer_generator_uses_chat_model():
    chat_model = FakeChatModel('{"answer": "你叫小明。"}')
    generator = DirectAnswerGenerator(chat_model)

    answer = generator.generate({"question": "我叫什么名字"})

    assert answer == "你叫小明。"
    assert chat_model.messages is not None
