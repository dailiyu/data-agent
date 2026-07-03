import asyncio

import pytest
from langchain_core.messages import AIMessage

from app.agent.keyword_expander import (
    KeywordExpander,
    parse_keyword_expansion_response,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)

    async def ainvoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_parse_keyword_expansion_response_deduplicates_keywords():
    keywords = parse_keyword_expansion_response(
        '{"keywords": ["销售额", "成交金额", "销售额", "", 123]}'
    )

    assert keywords == ["销售额", "成交金额"]


def test_parse_keyword_expansion_response_rejects_invalid_json():
    with pytest.raises(ValueError):
        parse_keyword_expansion_response("不是 JSON")


def test_keyword_expander_uses_chat_model():
    chat_model = FakeChatModel('{"keywords": ["销售额", "成交金额"]}')
    expander = KeywordExpander(chat_model=chat_model)

    keywords = expander.expand("查询销售额", ["销售额"])

    assert keywords == ["销售额", "成交金额"]
    assert chat_model.messages is not None
    assert "查询销售额" in chat_model.messages[0].content


def test_keyword_expander_supports_async_chat_model():
    chat_model = FakeChatModel('{"keywords": ["订单量", "订单数"]}')
    expander = KeywordExpander(chat_model=chat_model)

    keywords = asyncio.run(expander.expand_async("查询订单量", ["订单量"]))

    assert keywords == ["订单量", "订单数"]
