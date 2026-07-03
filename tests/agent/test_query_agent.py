import asyncio

from app.agent.query_agent import stream_keyword_expansion
from app.agent.query_agent import async_stream_keyword_expansion


class FakeKeywordExpander:
    def expand(self, question: str, extracted_keywords: list[str]) -> list[str]:
        return ["销售额", "成交金额"]

    async def expand_async(
        self,
        question: str,
        extracted_keywords: list[str],
    ) -> list[str]:
        return ["销售额", "成交金额"]


class BrokenKeywordExpander:
    def expand(self, question: str, extracted_keywords: list[str]) -> list[str]:
        raise ValueError("invalid json")

    async def expand_async(
        self,
        question: str,
        extracted_keywords: list[str],
    ) -> list[str]:
        raise ValueError("invalid json")


def test_stream_keyword_expansion_returns_events_in_order():
    events = list(
        stream_keyword_expansion(
            "查询华东地区销售额",
            keyword_expander=FakeKeywordExpander(),
        )
    )

    assert [event.type for event in events] == [
        "question_received",
        "keywords_extracted",
        "keywords_expanding",
        "keywords_expanded",
    ]
    assert events[-1].data["keywords"][:2] == ["华东地区", "销售额"] or "销售额" in events[-1].data["keywords"]
    assert "成交金额" in events[-1].data["keywords"]


def test_stream_keyword_expansion_returns_error_event():
    events = list(
        stream_keyword_expansion(
            "查询销售额",
            keyword_expander=BrokenKeywordExpander(),
        )
    )

    assert [event.type for event in events] == [
        "question_received",
        "keywords_extracted",
        "keywords_expanding",
        "error",
    ]
    assert events[-1].data == {"message": "invalid json"}


def test_async_stream_keyword_expansion_returns_events_in_order():
    async def collect_events():
        return [
            event
            async for event in async_stream_keyword_expansion(
                "查询华东地区销售额",
                keyword_expander=FakeKeywordExpander(),
            )
        ]

    events = asyncio.run(collect_events())

    assert [event.type for event in events] == [
        "question_received",
        "keywords_extracted",
        "keywords_expanding",
        "keywords_expanded",
    ]
    assert "成交金额" in events[-1].data["keywords"]
