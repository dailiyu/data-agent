from langchain_core.messages import AIMessage

from app.agent.question_resolver import (
    QuestionResolver,
    parse_question_resolution_response,
    resolve_question,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_question_resolver_returns_original_without_memory():
    chat_model = FakeChatModel('{"resolved_question": "不应该调用"}')
    resolver = QuestionResolver(chat_model)

    assert resolver.resolve("查询销售额", "无历史会话。") == "查询销售额"
    assert chat_model.messages is None


def test_question_resolver_uses_memory_context():
    chat_model = FakeChatModel('{"resolved_question": "查询华南地区销售额"}')
    resolver = QuestionResolver(chat_model)

    result = resolve_question(
        question="那华南呢？",
        memory_context="第 1 轮：\n- 用户问题：查询华东地区销售额",
        resolver=resolver,
    )

    assert result == "查询华南地区销售额"
    assert chat_model.messages is not None
    assert "那华南呢" in chat_model.messages[0].content


def test_parse_question_resolution_response_requires_resolved_question():
    try:
        parse_question_resolution_response('{"question": "查询销售额"}')
    except ValueError as exc:
        assert "resolved_question" in str(exc)
    else:
        raise AssertionError("expected ValueError")
